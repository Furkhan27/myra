"""Bounded public data refresh and source coverage for StockLens Release 1."""
import json
import sqlite3
from contextlib import closing
from datetime import timedelta, datetime
from urllib.parse import urlparse

from myra_app import delivery_market as market, delivery_research as core

DB=core.DB
BENCHMARK="^NSEI"
NSE="https://www.nseindia.com"


def init(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS release1_attempts (
      key TEXT PRIMARY KEY, checked TEXT NOT NULL, error TEXT
    );
    CREATE TABLE IF NOT EXISTS release1_filings (
      symbol TEXT NOT NULL, kind TEXT NOT NULL, date TEXT NOT NULL,
      title TEXT NOT NULL, url TEXT NOT NULL,
      PRIMARY KEY(symbol,kind,date,title,url)
    );
    CREATE TABLE IF NOT EXISTS release1_ownership (
      symbol TEXT NOT NULL, period TEXT NOT NULL, promoter_pct REAL,
      public_pct REAL, retrieved TEXT NOT NULL, url TEXT NOT NULL,
      PRIMARY KEY(symbol,period)
    );
    """)


def due(conn,key,hours):
    row=conn.execute("SELECT checked FROM release1_attempts WHERE key=?",(key,)).fetchone()
    return not row or row[0]<(market.now()-timedelta(hours=hours)).isoformat()


def attempt(conn,key,error=None):
    with conn:
        conn.execute("""INSERT INTO release1_attempts VALUES (?,?,?)
          ON CONFLICT(key) DO UPDATE SET checked=excluded.checked,error=excluded.error""",
          (key,market.now().isoformat(),error))


def benchmark(conn):
    return {r[0]:r[1] for r in conn.execute("SELECT date,close FROM prices WHERE ticker=? ORDER BY date",(BENCHMARK,))}


def refresh_benchmark(conn):
    if not due(conn,"benchmark_v2",3):
        return
    try:
        import yfinance as yf
        bars=market.extract_bars(yf.Ticker(BENCHMARK).history(period="5y",interval="1d",auto_adjust=False,actions=False,timeout=20))
        market.replace_prices(conn,BENCHMARK,bars)
        attempt(conn,"benchmark_v2")
    except Exception as exc:
        attempt(conn,"benchmark_v2",str(exc)[:240])


def parse_date(value):
    text=str(value or "").strip()
    for pattern,length in (("%Y-%m-%d",10),("%d-%b-%Y",11),("%d-%m-%Y",10)):
        try:
            return datetime.strptime(text[:length],pattern).date().isoformat()
        except ValueError:
            pass
    return None


def public_link(value,fallback):
    if not isinstance(value,str):
        return fallback
    p=urlparse(value)
    return value if p.scheme=="https" and p.hostname and (p.hostname=="nseindia.com" or p.hostname.endswith(".nseindia.com")) else fallback


def parse_filings(records,kind):
    if not isinstance(records,list):
        raise ValueError("Unexpected exchange response")
    result=[]
    for r in records:
        if not isinstance(r,dict):
            continue
        sym=str(r.get("symbol") or "").strip().upper()
        if kind=="announcement":
            d=parse_date(r.get("an_dt"))
            title=str(r.get("desc") or "").strip()
            url=public_link(r.get("attchmntFile"),NSE+"/companies-listing/corporate-filings-announcements")
        else:
            d=parse_date(r.get("exDate"))
            title=str(r.get("subject") or "").strip()
            url=NSE+"/companies-listing/corporate-filings-actions"
        if market.SYMBOL.fullmatch(sym) and d and title:
            result.append((sym,kind,d,title[:500],url))
    if records and not result:
        raise ValueError("Unrecognized exchange filing fields")
    return result


def parse_ownership(records,symbol):
    if not isinstance(records,list):
        raise ValueError("Unexpected shareholding response")
    result=[]
    for r in records:
        if not isinstance(r,dict) or str(r.get("symbol","")).upper()!=symbol:
            continue
        d=parse_date(r.get("date"))
        p=core.finite(r.get("pr_and_prgrp"))
        q=core.finite(r.get("public_val"))
        if d and p is not None and q is not None and 0<=p<=100 and 0<=q<=100 and p+q<=100.2:
            result.append((symbol,d,p,q,market.now().isoformat(),NSE+"/companies-listing/corporate-filings-shareholding-pattern"))
    if not result:
        raise ValueError("No matched promoter/public filing")
    return result


def get_nse(session,endpoint,params):
    response=session.get(NSE+"/api/"+endpoint,params=params,timeout=25)
    response.raise_for_status()
    return response.json()


def refresh_filings(conn,symbols,stop=None):
    import requests
    now=market.now()
    dmy=lambda d:d.strftime("%d-%m-%Y")
    tasks=[("announcements","corporate-announcements","announcement",now.date()-timedelta(days=7),now.date()),
           ("actions","corporates-corporateActions","action",now.date()-timedelta(days=30),now.date()+timedelta(days=30))]
    pending=[t for t in tasks if due(conn,t[0],12)]
    owners=[t[:-3] for t in symbols if t.endswith(".NS") and due(conn,"owner:"+t,24*7)][:4]
    if not pending and not owners:
        return
    with requests.Session() as session:
        session.headers.update({"User-Agent":"Mozilla/5.0","Accept":"application/json","Referer":NSE+"/"})
        try:
            session.get(NSE+"/companies-listing/corporate-filings-announcements",timeout=15).raise_for_status()
        except Exception as exc:
            for key,*_ in pending:
                attempt(conn,key,str(exc)[:240])
            for s in owners:
                attempt(conn,"owner:"+s+".NS",str(exc)[:240])
            return
        for key,endpoint,kind,start,end in pending:
            if stop is not None and stop.is_set():
                return
            try:
                data=get_nse(session,endpoint,{"index":"equities","from_date":dmy(start),"to_date":dmy(end)})
                rows=parse_filings(data,kind)
                with conn:
                    conn.executemany("INSERT OR IGNORE INTO release1_filings VALUES (?,?,?,?,?)",rows)
                attempt(conn,key)
            except Exception as exc:
                attempt(conn,key,str(exc)[:240])
        for symbol in owners:
            if stop is not None and stop.is_set():
                return
            key="owner:"+symbol+".NS"
            try:
                data=get_nse(session,"corporate-share-holdings-master",{"index":"equities","symbol":symbol,
                    "from_date":dmy(now.date()-timedelta(days=180)),"to_date":dmy(now.date())})
                rows=parse_ownership(data,symbol)
                with conn:
                    conn.executemany("INSERT OR REPLACE INTO release1_ownership VALUES (?,?,?,?,?,?)",rows)
                attempt(conn,key)
            except Exception as exc:
                attempt(conn,key,str(exc)[:240])
            if stop is not None and stop.wait(1):
                return


def refresh_extra(conn,stop=None,db=DB,priority_only=False):
    from myra_app.provider_batch import waves,cooling
    from myra_app.delivery_watchlist import tickers
    from myra_app.delivery_evidence import refresh
    init(conn)
    if not cooling():
        refresh_benchmark(conn)
    symbols=tickers(conn,True)
    refresh_filings(conn,symbols,stop)
    # New schema key forces a one-time recheck of previously misparsed statement caches.
    # Prioritize watched names and reserve two requests for the broader quality universe.
    from myra_app import delivery_intelligence as intel
    from myra_app.delivery_watchlist import sector_medians
    from myra_app.watchlist_rules import assess
    def statement_due(t):
        row=conn.execute("SELECT error FROM release1_attempts WHERE key=?",("statements_v2:"+t,)).fetchone()
        return due(conn,"statements_v2:"+t,6 if row and row[0] else 24*7)
    watched=[t for t in symbols if statement_due(t)]
    extra=[]
    with closing(core.ro("myra_valuation.db",db)) as val:
        val.row_factory=sqlite3.Row
        peers=sector_medians(val,conn)
        for item in ([] if priority_only else intel.listed(db)):
            t=item["ticker"]
            if t in symbols or not statement_due(t):
                continue
            f=intel.fundamentals_for(t,db,(val,conn))
            if assess(None,f,None,None,market.now(),peers.get(f.get("sector")))["long_status"]=="Review long-term quality":
                extra.append(t)
    queue=watched[:8]+extra[:2]
    def fetch(t):
        result=refresh(t,db)
        if not any(result.get("statements",{}).values()):
            return {"errors":["No annual statement rows returned",*result.get("errors",{}).values()]}
        return {"errors":list(result.get("errors",{}).values()),"ok":True}
    for t,result in waves(queue,fetch,stop,width=2):
        errors=result.get("errors",[])
        attempt(conn,"statements_v2:"+t,"; ".join(str(x) for x in errors)[:240] if errors else None)


def identity(conn,ticker,has_history=False):
    row=conn.execute("SELECT name,isin,active FROM securities WHERE ticker=?",(ticker,)).fetchone()
    if row:
        return {"status":"Exchange catalog match" if row[2] else "Inactive in catalog","name":row[0],"isin":row[1]}
    return {"status":"Local price history only" if has_history else "Symbol not verified","name":None,"isin":None}


def cached(conn,ticker):
    from myra_app.delivery_evidence import init as init_evidence
    init_evidence(conn)
    row=conn.execute("SELECT retrieved,payload FROM company_evidence WHERE ticker=?",(ticker,)).fetchone()
    return {**json.loads(row[1]),"retrieved":row[0]} if row else None


def disclosures(conn,ticker,db=DB):
    init(conn)
    if not ticker.endswith(".NS"):
        return {"coverage":"BSE official filings not integrated","filings":[],"ownership":None,"institutional":None,"pledge":None}
    symbol=ticker[:-3]
    cutoff=(market.now().date()-timedelta(days=90)).isoformat()
    rows=[dict(r) for r in conn.execute("SELECT kind,date,title,url FROM release1_filings WHERE symbol=? AND date>=? ORDER BY date DESC LIMIT 30",(symbol,cutoff))]
    owner=conn.execute("SELECT * FROM release1_ownership WHERE symbol=? ORDER BY period DESC LIMIT 1",(symbol,)).fetchone()
    institution=pledge=None
    try:
        with closing(core.ro("myra_governance.db",db)) as c:
            c.row_factory=sqlite3.Row
            r=c.execute("SELECT date,fii_pct,dii_pct,promoter_pct FROM shareholding_history WHERE symbol=? ORDER BY date DESC LIMIT 1",(symbol,)).fetchone()
            institution=dict(r) if r else None
            r=c.execute("SELECT date,promoter_holding,pledged_pct FROM pledged_history WHERE symbol=? ORDER BY date DESC LIMIT 1",(symbol,)).fetchone()
            pledge=dict(r) if r else None
    except sqlite3.Error:
        pass
    statuses={r[0]:{"checked":r[1],"error":r[2]} for r in conn.execute("SELECT key,checked,error FROM release1_attempts WHERE key IN (?,?,?)",("announcements","actions","owner:"+ticker))}
    return {"coverage":"NSE public web filings, not a licensed guaranteed feed. Institutional/pledge records are existing local records only.",
            "filings":rows,"ownership":dict(owner) if owner else None,"institutional":institution,"pledge":pledge,"checks":statuses}


def coverage(conn):
    init(conn)
    b=benchmark(conn)
    return {"benchmark_date":max(b,default=None),"filings":conn.execute("SELECT COUNT(*) FROM release1_filings").fetchone()[0],
            "ownership_symbols":conn.execute("SELECT COUNT(DISTINCT symbol) FROM release1_ownership").fetchone()[0],
            "checks":[dict(r) for r in conn.execute("SELECT key,checked,error FROM release1_attempts ORDER BY checked DESC LIMIT 30")]}
