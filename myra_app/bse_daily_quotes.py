"""Official BSE UDiFF daily close fallback. Never splice into adjusted OHLC."""
import csv,io,re
from datetime import timedelta,datetime
from myra_app import delivery_research as core
URL="https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{}_F_0000.CSV"
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS bse_daily_quotes(code TEXT NOT NULL,day TEXT NOT NULL,isin TEXT NOT NULL,close REAL NOT NULL,volume REAL,PRIMARY KEY(code,day));
    CREATE TABLE IF NOT EXISTS bse_quote_attempts(day TEXT PRIMARY KEY,checked TEXT NOT NULL,error TEXT);
    """)
def parse(body,day,catalog,min_rows=100):
    reader=csv.DictReader(io.StringIO(body.lstrip("\ufeff")))
    required={"TradDt","FinInstrmId","ISIN","ClsPric","TtlTradgVol"}
    if not required.issubset({k.strip() for k in reader.fieldnames or []}):raise ValueError("Unexpected BSE UDiFF header")
    out={}
    for raw in reader:
        r={k.strip():str(v or "").strip() for k,v in raw.items() if k}
        if r["TradDt"]!=day:raise ValueError("BSE report date mismatch")
        code=r["FinInstrmId"]; isin=r["ISIN"].upper()
        if not re.fullmatch(r"\d{6}",code) or catalog.get(code)!=isin:continue
        close=core.positive(r["ClsPric"]);vol=core.finite(r["TtlTradgVol"])
        if close is None or vol is None or vol<=0:continue
        if code in out and out[code][3]!=close:raise ValueError("Conflicting BSE daily closes")
        out[code]=(code,day,isin,close,vol)
    if len(out)<min_rows:raise ValueError("Insufficient catalog-matched BSE rows")
    return list(out.values())
def refresh(c,expected,now):
    if not expected:return
    init(c)
    old=c.execute("SELECT checked,error FROM bse_quote_attempts WHERE day=?",(expected,)).fetchone()
    if old and (old[1] is None or datetime.fromisoformat(old[0])>now-timedelta(hours=6)):return
    catalog={r[0]:r[1] for r in c.execute("SELECT symbol,isin FROM securities WHERE exchange='BSE' AND active=1")}
    if not catalog:return
    error=None
    try:
        import requests
        response=requests.get(URL.format(expected.replace("-","")),headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.bseindia.com/"},timeout=20,allow_redirects=False)
        response.raise_for_status()
        if response.status_code!=200 or len(response.content)>20_000_000:raise ValueError("Unexpected BSE response")
        rows=parse(response.text,expected,catalog)
        with c:c.executemany("INSERT OR REPLACE INTO bse_daily_quotes VALUES (?,?,?,?,?)",rows)
    except Exception as exc:error=str(exc)[:200]
    with c:c.execute("INSERT OR REPLACE INTO bse_quote_attempts VALUES (?,?,?)",(expected,now.isoformat(),error))
def quote(c,ticker):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='bse_daily_quotes'").fetchone():return None
    r=c.execute("SELECT q.day,q.close FROM bse_daily_quotes q JOIN securities s ON s.exchange='BSE' AND s.symbol=q.code AND s.isin=q.isin AND s.active=1 WHERE q.code=? ORDER BY q.day DESC LIMIT 1",(ticker[:-3],)).fetchone()
    return {"date":r[0],"close":r[1],"source":"Official BSE daily close"} if r else None
