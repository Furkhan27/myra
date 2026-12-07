from myra_app.vantage_progress import report
"""Local watchlist and daily public-company research.

Watchlist symbols are sent individually to the public provider only after
monitoring is enabled. No portfolio, login or brokerage access.
"""
import json
from contextlib import closing
from datetime import timedelta
from statistics import median
from collections import defaultdict

from myra_app import delivery_market as market
from myra_app import delivery_research as core
from myra_app import delivery_intelligence as intel
from myra_app.watchlist_rules import parse_symbols, assess, MAX_WATCH, TICKER

from myra_app import watchlist_store as store

DB=core.DB


def init(conn):
    store.init(conn)
    conn.execute("""CREATE TABLE IF NOT EXISTS watch_news (
        ticker TEXT PRIMARY KEY, checked TEXT NOT NULL, retrieved TEXT,
        headlines TEXT, error TEXT
    )""")


def tickers(conn, monitored_only=False):
    init(conn)
    if monitored_only and not market.get_state(conn,"watch_monitor",False):
        return []
    return store.tickers(conn)


def add(text, db=DB, group_id=store.DEFAULT):
    if not isinstance(text,str) or len(text)>30000:
        raise ValueError("Paste a list of stock symbols (maximum 500).")
    good,bad=parse_symbols(text)
    with closing(market.connect(db)) as conn:
        init(conn)
        added=store.add_members(conn,group_id,good,market.now().isoformat(),MAX_WATCH)
    return {"added":added,"rejected":bad}


def remove(ticker,db=DB,group_id=store.DEFAULT):
    with closing(market.connect(db)) as conn:
        init(conn)
        store.remove_member(conn,group_id,ticker)


def save_group(name,ident=None,db=DB):
    with closing(market.connect(db)) as conn:
        init(conn)
        return store.save_group(conn,name,market.now().isoformat(),ident)


def delete_group(ident,db=DB):
    with closing(market.connect(db)) as conn:
        init(conn)
        store.delete_group(conn,ident)


def transfer(source,destination,ticker,move,db=DB):
    with closing(market.connect(db)) as conn:
        init(conn)
        store.transfer(conn,source,destination,ticker,move,market.now().isoformat())



def monitoring(enabled,db=DB):
    with closing(market.connect(db)) as conn:
        market.set_state(conn,"watch_monitor",bool(enabled))


def expected_session():
    try:
        from myra_app.data_readiness import _expected_date
        return _expected_date()
    except Exception:
        return None


def sector_medians(val,cache):
    groups=defaultdict(list)
    seen=set()
    cutoff=(market.now()-timedelta(days=45)).date().isoformat()
    for row in val.execute("SELECT symbol,sector,pe,last_updated FROM fundamentals"):
        if str(row["last_updated"] or "")[:10]<cutoff:
            continue
        p=core.positive(row["pe"])
        if p and row["sector"]:
            groups[row["sector"]].append(p)
            seen.add(row["symbol"]+".NS")
    for row in cache.execute("SELECT ticker,data,retrieved FROM snapshots"):
        if row[0] in seen or str(row[2] or "")[:10]<cutoff:
            continue
        f=json.loads(row[1])
        p=core.positive(f.get("pe"))
        if p and f.get("sector"):
            groups[f["sector"]].append(p)
    return {s:median(values) for s,values in groups.items() if len(values)>=5}


def dashboard(db=DB,expected=None):
    import sqlite3
    expected=expected if expected is not None else expected_session()
    now=market.now()
    rows=[]
    with closing(market.connect(db)) as cache,closing(core.ro("myra_technical.db",db)) as tech,closing(core.ro("myra_valuation.db",db)) as val:
        val.row_factory=sqlite3.Row
        symbols=tickers(cache)
        memberships=store.members(cache)
        lists=store.groups(cache)
        report(5,"Preparing market context")
        medians=sector_medians(val,cache)
        from myra_app import release1_engine as r1
        ctx=r1.context(tech,val,cache,db)
        ctx=(expected,ctx[1],ctx[2])
        for j,ticker in enumerate(symbols):
            report(20+int(77*j/max(1,len(symbols))),"Reviewing watchlists",f"{j}/{len(symbols)} securities checked")
            bars,source=intel.bars_for(ticker,db,65,(tech,cache))
            technical=intel.metrics(bars)
            f=intel.fundamentals_for(ticker,db,(val,cache))
            price_date=bars[-1][0] if bars else None
            assessment=assess(technical,f,price_date,expected,now,medians.get(f.get("sector")))
            extra=r1.evaluate(ticker,bars,f,tech,val,cache,ctx,db)
            assessment["fresh_price"]=bool(price_date and expected and price_date==expected)
            assessment["swing_status"]=extra["swing_analysis"]["status"]
            assessment["swing_checks"]=extra["swing_analysis"]["checks"]
            assessment["long_status"]=r1.quality_status(assessment["long_status"],extra)
            assessment["quality_checks"]+=extra["financial_analysis"]["checks"]
            from myra_app.data_gap_details import describe_gaps
            assessment.update(describe_gaps(price_date,expected,technical,f,medians.get(f.get("sector")),extra,now))
            news=cache.execute("SELECT retrieved,headlines,error,checked FROM watch_news WHERE ticker=?",(ticker,)).fetchone()
            attempt=cache.execute("SELECT checked,error FROM attempts WHERE ticker=?",(ticker,)).fetchone()
            quote=None
            if ticker.endswith(".BO"):
                from myra_app.bse_daily_quotes import quote as bse_quote
                quote=bse_quote(cache,ticker)
            else:
                r=cache.execute("SELECT date,close FROM nse_delivery WHERE symbol=? ORDER BY date DESC LIMIT 1",(ticker[:-3],)).fetchone()
                if r:quote={"date":r[0],"close":r[1],"source":"Official NSE daily close"}
            if quote and price_date and quote["date"]<price_date:quote=None
            rows.append({**extra,"official_quote":quote,"provider_ticker":market.provider_ticker(ticker),"ticker":ticker,"group_ids":memberships.get(ticker,[]),"symbol":ticker[:-3],"price_date":price_date,
                "price_source":source,"last_close":core.positive(bars[-1][4]) if bars else None,"technical":technical,
                "fundamentals":{k:core.finite(f.get(k)) for k in ("roe","sales_growth","profit_growth","pe","debt_to_equity")},
                "sector":f.get("sector"),"fundamentals_date":f.get("last_updated"),
                "news":json.loads(news[1]) if news and news[1] else [],
                "news_retrieved":news[0] if news else None,"news_error":news[2] if news else None,
                "news_checked":news[3] if news else None,"price_checked":attempt[0] if attempt else None,
                "price_error":attempt[1] if attempt else None,**assessment})
        enabled=market.get_state(cache,"watch_monitor",False)
    rows.sort(key=lambda r:(not bool(r.get("opportunity",{}).get("matches")),r["long_status"]!="Review long-term quality",r["ticker"]))
    return {"expected_session":expected,"generated":now.isoformat(),"monitoring":enabled,
            "worker_enabled":__import__("os").getenv("MYRA_DELIVERY_AUTO_SYNC")=="1",
            "groups":lists,"rows":rows,"notes":"Provisional research filters, not buy/sell signals. Prices must match the expected completed session. Missing data is not a positive signal. Financial snapshots and headlines are unverified secondary-source information."}


def refresh_news(conn,stop=None,limit=20):
    """Bounded parallel retrieval; retain last success on failure."""
    import yfinance as yf
    from myra_app.delivery_evidence import safe_news
    from myra_app.provider_batch import waves
    init(conn)
    cutoff=(market.now()-timedelta(hours=22)).isoformat()
    retry=(market.now()-timedelta(hours=2)).isoformat()
    checks={r[0]:(r[1],r[2]) for r in conn.execute("SELECT ticker,checked,error FROM watch_news")}
    symbols=sorted(tickers(conn,True),key=lambda t:(checks.get(t,("",None))[0],t))
    def due(t):
        checked,error=checks.get(t,("",None))
        return checked<(retry if error else cutoff)
    def fetch(t):
        return {"items":safe_news(yf.Ticker(market.provider_ticker(t)).news or [])}
    count=0
    for ticker,result in waves([t for t in symbols if due(t)][:limit],fetch,stop):
        now=market.now().isoformat()
        if "items" in result:
            with conn:
                conn.execute("""INSERT INTO watch_news VALUES (?,?,?,?,NULL)
                 ON CONFLICT(ticker) DO UPDATE SET checked=excluded.checked,retrieved=excluded.retrieved,
                 headlines=excluded.headlines,error=NULL""",(ticker,now,now,json.dumps(result["items"])))
            count+=1
        else:
            error="; ".join(result.get("errors",[]))[:300]
            with conn:
                conn.execute("""INSERT INTO watch_news(ticker,checked,error) VALUES (?,?,?)
                 ON CONFLICT(ticker) DO UPDATE SET checked=excluded.checked,error=excluded.error""",(ticker,now,error))
    return count
