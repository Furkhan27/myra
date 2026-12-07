"""Read-only daily candles and isolated, optional intraday display cache."""
from datetime import timedelta
from threading import Lock
from time import monotonic
from myra_app import delivery_intelligence as intel,delivery_market as market,delivery_research as core
from myra_app.vantage_progress import report

_cache={}
_lock=Lock()

def candle(date,values):
    o,h,l,c=(core.positive(x) for x in values[:4])
    if None in (o,h,l,c) or h<max(o,c,l) or l>min(o,c):
        return None
    v=core.finite(values[4])
    return {"date":str(date),"open":o,"high":h,"low":l,"close":c,
            "volume":v if v is not None and v>=0 else None}

def daily(ticker,db=core.DB):
    rows,source=intel.bars_for(ticker,db,20000)
    result=[r for row in rows if (r:=candle(row[0],row[1:6])) is not None]
    return {"history":result,"source":source,"interval":"1d",
            "note":"Stored daily OHLC; prices may be split-adjusted. One price series, no provider splicing."}

def intraday(ticker,automatic=False):
    # Chart-only. Opening a stock can auto-fetch online; offline requires explicit selection.
    import os
    from myra_app.provider_batch import cooling,rate_limited,cool_down
    with _lock:
        cached=_cache.get(ticker)
        if cached and monotonic()-cached[0]<60:return cached[1]
    if automatic and os.getenv("MYRA_DELIVERY_AUTO_SYNC")!="1":
        if cached:
            return {**cached[1],"note":"Offline mode: last cached intraday data."}
        raise ValueError("Offline mode: select 1D again to request public intraday prices, or choose a stored daily range.")
    if cooling():
        if cached:
            return {**cached[1],"note":"Provider cooldown: showing last cached intraday prices."}
        raise ValueError("Public data provider is cooling down after a rate limit; use a stored daily range.")
    import yfinance as yf
    report(10,"Requesting 5-minute prices","Waiting for the public provider")
    try:
        frame=yf.Ticker(market.provider_ticker(ticker)).history(period="5d",interval="5m",auto_adjust=False,actions=False,timeout=20)
    except Exception as exc:
        if rate_limited(exc):
            cool_down()
        if cached:
            return {**cached[1],"note":"Provider unavailable: last cached intraday data."}
        raise ValueError("Intraday provider unavailable; use daily ranges.") from exc
    report(75,"Validating intraday candles")
    rows=[]
    now=market.now()
    for stamp,row in frame.iterrows():
        if getattr(stamp,"tzinfo",None) is None:
            # Do not guess an unknown source timezone.
            continue
        stamp=stamp.tz_convert("Asia/Kolkata")
        if stamp.to_pydatetime()+timedelta(minutes=5)>now or not (9*60+15<=stamp.hour*60+stamp.minute<15*60+30):
            continue
        r=candle(stamp.isoformat(),[row.get(k) for k in ("Open","High","Low","Close","Volume")])
        if r:rows.append(r)
    if not rows:
        raise ValueError("No usable completed 5-minute candles returned for this security.")
    latest=max(r["date"][:10] for r in rows)
    rows=sorted({r["date"]:r for r in rows}.values(),key=lambda r:r["date"])
    sessions=sorted({r["date"][:10] for r in rows})[-5:]
    rows=[r for r in rows if r["date"][:10] in sessions]
    result={"history":rows,"source":"Yahoo Finance · 5-minute","interval":"5m","session":latest,
            "note":"Latest available sessions, IST. Delayed or incomplete provider data; not a live quote. Chart-only."}
    with _lock:
        _cache[ticker]=(monotonic(),result)
        if len(_cache)>64:
            del _cache[min(_cache,key=lambda k:_cache[k][0])]
    return result
