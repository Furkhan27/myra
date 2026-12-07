"""Independent Yahoo daily cache and exchange security discovery.

Never append vendor candles to the existing EOD2 adjusted series. No portfolio
symbols, credentials, broker connections or intraday data are used.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from myra_app.delivery_research import DB, finite, positive
from myra_app.local_data_sync import snapshot

IST = timezone(timedelta(hours=5, minutes=30))
NSE = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
BSE = "https://api.bseindia.com/BseIndiaAPI/api/ListofScripData/w"
ISIN = re.compile(r"^INE[A-Z0-9]{9}$")
SYMBOL = re.compile(r"^[A-Z0-9&_-]{1,40}$")
LOCK = threading.Lock()


def now():
    return datetime.now(IST)


def connect(db=DB):
    path = Path(db) / "delivery_market.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS securities (
      exchange TEXT NOT NULL, symbol TEXT NOT NULL, isin TEXT NOT NULL,
      name TEXT, ticker TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
      PRIMARY KEY(exchange,symbol)
    );
    CREATE TABLE IF NOT EXISTS prices (
      ticker TEXT NOT NULL, date TEXT NOT NULL, open REAL NOT NULL,
      high REAL NOT NULL, low REAL NOT NULL, close REAL NOT NULL, volume REAL,
      PRIMARY KEY(ticker,date)
    );
    CREATE TABLE IF NOT EXISTS snapshots (
      ticker TEXT PRIMARY KEY, retrieved TEXT NOT NULL, data TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS attempts (
      ticker TEXT PRIMARY KEY, checked TEXT NOT NULL, error TEXT
    );
    CREATE TABLE IF NOT EXISTS nse_delivery (
      symbol TEXT NOT NULL,date TEXT NOT NULL,series TEXT,close REAL,volume REAL,
      delivery_qty REAL,delivery_pct REAL,PRIMARY KEY(symbol,date)
    );
    CREATE TABLE IF NOT EXISTS state (
      key TEXT PRIMARY KEY, value TEXT NOT NULL
    );
    """)
    return conn


def set_state(conn, key, value):
    with conn:
        conn.execute("INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, json.dumps(value)))


def get_state(conn, key, default=None):
    row = conn.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def nse_records(body):
    reader = csv.DictReader(io.StringIO(body.lstrip("\ufeff")))
    records = []
    for raw in reader:
        row = {k.strip().upper(): str(v or "").strip() for k, v in raw.items() if k}
        symbol, isin = row.get("SYMBOL", "").upper(), row.get("ISIN NUMBER", "").upper()
        if row.get("SERIES") not in ("EQ", "BE", "BZ") or not SYMBOL.fullmatch(symbol) or not ISIN.fullmatch(isin):
            continue
        records.append(("NSE", symbol, isin, row.get("NAME OF COMPANY"), symbol + ".NS"))
    return records


def bse_records(body):
    if not isinstance(body, list):
        raise ValueError("Unexpected BSE response")
    records = []
    for raw in body:
        row = {str(k).upper(): str(v or "").strip() for k, v in raw.items()}
        code = row.get("SCRIP_CD") or row.get("SCRIPCODE") or row.get("SECURITY_CODE")
        isin = (row.get("ISIN_NUMBER") or row.get("ISIN") or "").upper()
        if not code or not re.fullmatch(r"\d{6}", code) or not ISIN.fullmatch(isin):
            continue
        if row.get("STATUS", "Active").lower() != "active":
            continue
        records.append(("BSE", code, isin, row.get("SCRIP_NAME") or row.get("ISSUER_NAME"), code + ".BO"))
    return records


def replace_catalog(conn, exchange, records):
    # Reject partial/HTML/schema-changed responses before modifying current data.
    if len({r[1] for r in records}) < 500 or any(r[0] != exchange for r in records):
        raise ValueError(f"{exchange} catalog unexpectedly small or invalid")
    with conn:
        conn.execute("UPDATE securities SET active=0 WHERE exchange=?", (exchange,))
        conn.executemany("""INSERT INTO securities(exchange,symbol,isin,name,ticker,active)
            VALUES (?,?,?,?,?,1) ON CONFLICT(exchange,symbol) DO UPDATE SET
            isin=excluded.isin,name=excluded.name,ticker=excluded.ticker,active=1""", records)
    set_state(conn, "catalog_" + exchange, now().isoformat())


def refresh_catalog(conn):
    import requests
    errors = {}
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json,text/csv,*/*"}
    for exchange in ("NSE", "BSE"):
        stamp = get_state(conn, "catalog_" + exchange)
        if stamp and datetime.fromisoformat(stamp) > now() - timedelta(days=7):
            continue
        try:
            if exchange == "NSE":
                r = requests.get(NSE, headers=headers, timeout=25)
                r.raise_for_status()
                records = nse_records(r.text)
            else:
                r = requests.get(BSE, params={"Group": "", "Scripcode": "", "industry": "",
                    "segment": "Equity", "status": "Active"},
                    headers={**headers, "Referer": "https://www.bseindia.com/"}, timeout=25)
                r.raise_for_status()
                records = bse_records(r.json())
            replace_catalog(conn, exchange, records)
        except Exception as exc:
            errors[exchange] = str(exc)[:300]
    return errors


def eligible(conn):
    # One company/security per ISIN, NSE preferred. BSE-only kept distinct.
    rows = conn.execute("SELECT * FROM securities WHERE active=1 ORDER BY CASE exchange WHEN 'NSE' THEN 0 ELSE 1 END,symbol").fetchall()
    seen = set()
    result = []
    for row in rows:
        if row["isin"] not in seen:
            seen.add(row["isin"])
            result.append(dict(row))
    return result


def extract_bars(frame, today=None):
    """A single internally consistent split-adjusted vendor snapshot."""
    today = today or now()
    rows = []
    for stamp, row in frame.iterrows():
        date = stamp.date()
        if date > today.date() or (date == today.date() and today.hour < 19):
            continue
        o,h,l,c = (positive(row.get(k)) for k in ("Open","High","Low","Close"))
        v = finite(row.get("Volume"))
        if None in (o,h,l,c) or h < max(o,c) or l > min(o,c) or h < l:
            continue
        rows.append((date.isoformat(),o,h,l,c,v if v is not None and v >= 0 else None))
    return sorted({r[0]:r for r in rows}.values())


def replace_prices(conn, ticker, bars):
    if len(bars) < 50:
        raise ValueError("Fewer than 50 valid daily bars; previous cache retained")
    old = conn.execute("SELECT MAX(date),COUNT(*) FROM prices WHERE ticker=?", (ticker,)).fetchone()
    if old[0] and (bars[-1][0] < old[0] or len(bars) < old[1] * 0.75):
        raise ValueError("Vendor response regressed; previous cache retained")
    with conn:
        conn.execute("DELETE FROM prices WHERE ticker=?", (ticker,))
        conn.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)", [(ticker,*r) for r in bars])


# Exchange code remains the canonical key. These explicit vendor aliases
# correspond to Yahoo Finance company quote pages, not guessed NSE symbols.
BSE_PROVIDER_ALIASES = {
    "505685.BO": "TAPARIA.BO",
    "511447.BO": "SYLPH.BO",
    "521005.BO": "TITANIN.BO",
    "530407.BO": "EPIC.BO",
    "531205.BO": "SPRIGHT.BO",
    "531814.BO": "TIRSARJ.BO",
    "540693.BO": "SHISHIND.BO",
    "542046.BO": "VIVIDM.BO",
    "543285.BO": "RCAN.BO",
    "543499.BO": "ACHYUT.BO",
}


def provider_ticker(ticker):
    return BSE_PROVIDER_ALIASES.get(ticker,ticker)


def requeue_aliases(conn):
    """Recheck changed provider identities once, retaining all cached evidence."""
    from myra_app.delivery_watchlist import init as init_watchlist
    from myra_app.release1_data import init as init_research
    init_watchlist(conn)
    init_research(conn)
    with conn:
        for canonical,vendor in BSE_PROVIDER_ALIASES.items():
            key="provider_mapping:"+canonical
            if get_state(conn,key)==vendor:
                continue
            # Requeue stale attempts, but retain the prior price and news results.
            conn.execute("DELETE FROM attempts WHERE ticker=?",(canonical,))
            conn.execute("UPDATE watch_news SET checked='' WHERE ticker=?",(canonical,))
            conn.execute("DELETE FROM release1_attempts WHERE key IN (?,?)",
                         ("statements:"+canonical,"statements_v2:"+canonical))
            conn.execute("INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (key,json.dumps(vendor)))


def refresh_batch(conn, limit=80, stop=None, priority_only=False, only_ticker=None):
    import yfinance as yf
    from myra_app.provider_batch import waves,cooling
    candidates = eligible(conn)
    from myra_app.delivery_watchlist import tickers, expected_session
    from myra_app.paper_delivery import active_tickers
    priority=set(tickers(conn,True)) | set(active_tickers(conn))
    if only_ticker:priority.add(only_ticker)
    expected=expected_session()
    known={r["ticker"] for r in candidates}
    candidates.extend({"ticker":t,"exchange":"NSE" if t.endswith(".NS") else "BSE","symbol":t[:-3]}
                      for t in priority if t not in known)
    attempts = {r["ticker"]:r["checked"] for r in conn.execute("SELECT ticker,checked FROM attempts")}
    failed={r[0] for r in conn.execute("SELECT ticker FROM attempts WHERE error IS NOT NULL")}
    snapshots={r[0]:r[1] for r in conn.execute("SELECT ticker,retrieved FROM snapshots")}
    missing_retry=(now()-timedelta(hours=2)).isoformat()
    cutoff = (now() - timedelta(hours=22)).isoformat()
    latest={r[0]:r[1] for r in conn.execute("SELECT ticker,MAX(date) FROM prices GROUP BY ticker")}
    # Avoid per-ticker vendor downloads when a complete local source already covers the session.
    try:
        from myra_app.delivery_research import ro,universe
        # Resolve the DB directory from this connection, including isolated test databases.
        db=Path(conn.execute("PRAGMA database_list").fetchone()[2]).parent
        with closing(ro("myra_technical.db",db)) as tech:
            if priority_only or only_ticker:
                local_rows=[(t[:-3],tech.execute("SELECT MAX(date) FROM technical_data WHERE symbol=?",(t[:-3],)).fetchone()[0]) for t in priority if t.endswith(".NS")]
            else:local_rows=tech.execute("SELECT symbol,MAX(date) FROM technical_data GROUP BY symbol")
            for sym,d in local_rows:
                t=sym+".NS";latest[t]=max(latest.get(t,""),d or "")
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='eod2_imports'").fetchone():
            for t,d in conn.execute("SELECT ticker,latest FROM eod2_imports WHERE rows>0"):
                latest[t]=max(latest.get(t,""),d)
        priority |= set(t+".NS" for t in universe(db)) if not priority_only else set()
    except (sqlite3.Error,OSError):pass
    watched=set(tickers(conn,True)) | set(active_tickers(conn))
    retry=(now()-timedelta(minutes=30)).isoformat()
    def due(r):
        t=r["ticker"]
        checked=attempts.get(t,"")
        if only_ticker:return t==only_ticker and checked<(now()-timedelta(minutes=15)).isoformat()
        if expected and latest.get(t,"")>=expected and snapshots.get(t,"")>=(now()-timedelta(days=7)).isoformat():return False
        return (not priority_only or t in priority) and (checked<cutoff or (t in priority and expected and (latest.get(t) or "")<expected and checked<retry) or (t in priority and t in failed and checked<missing_retry and t not in snapshots))
    pending = sorted((r for r in candidates if due(r)),
                     key=lambda r: (r["ticker"] not in watched,r["ticker"] not in priority,attempts.get(r["ticker"], ""),r["exchange"]!="NSE",r["symbol"]))
    snaps={r[0]:r[1] for r in conn.execute("SELECT ticker,retrieved FROM snapshots")}
    snap_cutoff=(now()-timedelta(days=7)).isoformat()
    counts = {"attempted":0,"prices_updated":0,"fundamentals_updated":0,"failures":0}
    def fetch(row):
        ticker=row["ticker"]
        obj=yf.Ticker(provider_ticker(ticker))
        result={"errors":[]}
        try:
            if only_ticker or not expected or latest.get(ticker,"")<expected:
                result["bars"]=extract_bars(obj.history(period="1y",interval="1d",auto_adjust=False,actions=False,timeout=20))
        except Exception as exc:
            result["errors"].append("Prices: "+str(exc)[:220])
        from myra_app.provider_batch import rate_limited
        if (only_ticker or snaps.get(ticker,"")<snap_cutoff) and not any(rate_limited(x) for x in result["errors"]):
            try:
                data=snapshot(obj.info)
                data["report_period"]=None
                result["snapshot"]=data
            except Exception as exc:
                result["errors"].append("Fundamentals: "+str(exc)[:220])
        return result
    for row,result in waves(pending[:limit],fetch,stop):
        ticker=row["ticker"]
        errors=result.get("errors",[])
        counts["attempted"]+=1
        if "bars" in result:
            try:
                replace_prices(conn,ticker,result["bars"])
                counts["prices_updated"]+=1
            except ValueError as exc:
                errors.append(str(exc))
        if "snapshot" in result:
            with conn:
                conn.execute("INSERT INTO snapshots VALUES (?,?,?) ON CONFLICT(ticker) DO UPDATE SET retrieved=excluded.retrieved,data=excluded.data",
                             (ticker,now().isoformat(),json.dumps(result["snapshot"],allow_nan=False)))
            counts["fundamentals_updated"]+=1
        error="; ".join(errors)[:300] if errors else None
        counts["failures"]+=bool(error)
        with conn:
            conn.execute("INSERT INTO attempts VALUES (?,?,?) ON CONFLICT(ticker) DO UPDATE SET checked=excluded.checked,error=excluded.error",
                         (ticker,now().isoformat(),error))
    counts["provider_cooldown"]=cooling()
    return counts


def refresh_once(limit=80, stop=None, db=DB, priority_only=False):
    if not LOCK.acquire(blocking=False):
        return {"state":"already running"}
    try:
        with closing(connect(db)) as conn:
            set_state(conn,"sync",{"state":"running","started":now().isoformat()})
            try:
                requeue_aliases(conn)
                errors = {} if priority_only else refresh_catalog(conn)
                from myra_app.delivery_nse_reports import refresh_reports
                reports = {"downloaded":0,"unavailable":0,"errors":[]} if priority_only else refresh_reports(conn, now(), stop=stop)
                from myra_app.delivery_watchlist import refresh_news
                result = refresh_batch(conn,limit,stop,priority_only=priority_only)
                news_updated = refresh_news(conn,stop,limit=12 if priority_only else 25)
                from myra_app.release1_data import refresh_extra
                refresh_extra(conn,stop,db,priority_only=priority_only)
                from myra_app.provider_batch import cooling
                result["provider_cooldown"]=cooling()
                if not priority_only:
                    from myra_app.bse_daily_quotes import refresh as refresh_bse
                    from myra_app.delivery_watchlist import expected_session
                    refresh_bse(conn,expected_session(),now())
                result["official_reports"] = reports
                result["priority_only"]=priority_only
                result["watchlist_news_updated"] = news_updated
                try:
                    from myra_app.paper_delivery import refresh as refresh_paper
                    refresh_paper(db)
                except Exception as exc:
                    result["paper_error"] = str(exc)[:200]
                try:
                    from myra_app.opportunity_monitor import cycle
                    cycle(db)
                except Exception as exc:
                    result["opportunity_error"]=str(exc)[:200]
                result.update(state="partial" if errors or reports["errors"] or result["failures"] or result.get("paper_error") or result.get("provider_cooldown") or result.get("opportunity_error") else "checked",
                              catalog_errors=errors,finished=now().isoformat())
            except Exception as exc:
                result = {"state":"error","error":str(exc)[:300],"finished":now().isoformat()}
            set_state(conn,"sync",result)
            return result
    finally:
        LOCK.release()


def worker(stop):
    """Prioritize local histories and NIFTY 500; bounded provider cooldown."""
    last_full=None
    while not stop.is_set():
        try:
            full=last_full is None or time.monotonic()-last_full>=900
            if full:
                from myra_app.vantage_eod2 import sync
                sync(stop=stop)
            refresh_once(limit=60 if full else 24,stop=stop,priority_only=not full)
            if full:
                last_full=time.monotonic()
            if not stop.is_set():
                from myra_app.opportunity_monitor import daily_ai
                daily_ai()
        except Exception:
            import logging
            logging.getLogger(__name__).exception("Delivery refresh failed")
        stop.wait(120)


def coverage(db=DB):
    with closing(connect(db)) as conn:
        rows = eligible(conn)
        latest = conn.execute("SELECT MAX(date) FROM prices WHERE ticker NOT LIKE '^%'").fetchone()[0]
        have = {r[0] for r in conn.execute("SELECT ticker FROM prices WHERE date=?", (latest,))}
        snap = {r[0] for r in conn.execute("SELECT ticker FROM snapshots")}
        official=conn.execute("SELECT MAX(date) FROM nse_delivery").fetchone()[0]
        official_count=conn.execute("SELECT COUNT(*) FROM nse_delivery WHERE date=? AND delivery_pct IS NOT NULL",(official,)).fetchone()[0]
        return {"official_delivery_date":official,"official_delivery_count":official_count,
                "NSE":sum(r["exchange"]=="NSE" for r in rows),
                "BSE_only":sum(r["exchange"]=="BSE" for r in rows),
                "catalog_total":len(rows),"price_latest":latest,
                "prices_latest":sum(r["ticker"] in have for r in rows),
                "fundamental_count":sum(r["ticker"] in snap for r in rows),
                "sync":get_state(conn,"sync",{"state":"not started"}),
                "catalog_nse":get_state(conn,"catalog_NSE"),
                "catalog_bse":get_state(conn,"catalog_BSE")}
