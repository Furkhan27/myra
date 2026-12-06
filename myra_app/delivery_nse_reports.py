"""Official NSE cash-market delivery reports, isolated from adjusted OHLCV."""
import csv
import io
from datetime import datetime, timedelta

from myra_app.delivery_research import finite, positive

REPORT = "https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{}.csv"


def parse_report(body, session, min_rows=500):
    """Require an exact session and valid reported delivery percentages."""
    result = {}
    series_priority = {"EQ": 0, "BE": 1, "BZ": 2, "SM": 3, "ST": 4}
    reader = csv.DictReader(io.StringIO(body.lstrip("\ufeff")))
    names = {k.strip().upper() for k in (reader.fieldnames or [])}
    required = {"SYMBOL","SERIES","DATE1","CLOSE_PRICE","TTL_TRD_QNTY","DELIV_QTY","DELIV_PER"}
    if not required.issubset(names):
        raise ValueError("Unexpected NSE report header")
    for raw in reader:
        r = {k.strip().upper():str(v or "").strip() for k,v in raw.items() if k}
        d = datetime.strptime(r["DATE1"],"%d-%b-%Y").date()
        if d != session:
            raise ValueError("NSE report date mismatch")
        sym,series = r["SYMBOL"].upper(),r["SERIES"].upper()
        if not sym or series not in series_priority:
            continue
        close=positive(r["CLOSE_PRICE"])
        volume=positive(r["TTL_TRD_QNTY"])
        quantity=finite(r["DELIV_QTY"])
        pct=finite(r["DELIV_PER"])
        if close is None or volume is None:
            continue
        if quantity is None or pct is None or not 0<=quantity<=volume or not 0<=pct<=100 or abs(quantity/volume*100-pct)>0.2:
            quantity,pct=None,None
        item=(sym,session.isoformat(),series,close,volume,quantity,pct)
        if sym not in result or series_priority[series]<series_priority[result[sym][2]]:
            result[sym]=item
    if len(result)<min_rows:
        raise ValueError("NSE report has insufficient equity coverage")
    return list(result.values())


def refresh_reports(conn, now, max_requests=8, stop=None):
    """Catch up recent reports; never label a missing file as a holiday."""
    import requests
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS nse_delivery (
        symbol TEXT NOT NULL,date TEXT NOT NULL,series TEXT,
        close REAL,volume REAL,delivery_qty REAL,delivery_pct REAL,
        PRIMARY KEY(symbol,date));
      CREATE TABLE IF NOT EXISTS nse_report_attempts (
        date TEXT PRIMARY KEY,checked TEXT NOT NULL,status TEXT NOT NULL);
    """)
    known={r[0]:(r[1],r[2]) for r in conn.execute("SELECT date,checked,status FROM nse_report_attempts")}
    dates=[]
    for ago in range(46):
        day=now.date()-timedelta(days=ago)
        if ago==0 and now.hour<19:
            continue
        old=known.get(day.isoformat())
        if old and old[1]=="ok":
            continue
        # Weekend publication is uncommon but possible; check once per week.
        if old and datetime.fromisoformat(old[0]) > now-timedelta(hours=22 if ago<7 else 168):
            continue
        dates.append(day)
    result={"downloaded":0,"unavailable":0,"errors":[]}
    for day in dates[:max_requests]:
        if stop is not None and stop.is_set():
            break
        status="unavailable"
        try:
            response=requests.get(REPORT.format(day.strftime("%d%m%Y")),
                 headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.nseindia.com/"},
                 timeout=20)
            if response.status_code==404:
                result["unavailable"]+=1
            else:
                response.raise_for_status()
                records=parse_report(response.text,day)
                with conn:
                    conn.executemany("""INSERT INTO nse_delivery VALUES (?,?,?,?,?,?,?)
                      ON CONFLICT(symbol,date) DO UPDATE SET series=excluded.series,close=excluded.close,
                      volume=excluded.volume,delivery_qty=excluded.delivery_qty,delivery_pct=excluded.delivery_pct""",records)
                status="ok"
                result["downloaded"]+=1
        except Exception as exc:
            status="error"
            result["errors"].append(f"{day}: {str(exc)[:180]}")
        with conn:
            conn.execute("""INSERT INTO nse_report_attempts VALUES (?,?,?)
               ON CONFLICT(date) DO UPDATE SET checked=excluded.checked,status=excluded.status""",
               (day.isoformat(),now.isoformat(),status))
        if status=="error" and any(x in result["errors"][-1].lower() for x in ("429","403","rate limit")):
            break
        if stop is not None and stop.wait(1):
            break
    return result
