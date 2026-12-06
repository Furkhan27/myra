"""Saved research levels and daily close monitoring; never executes trades."""
from contextlib import closing
from datetime import date
import math
import uuid

from myra_app import delivery_market as market, delivery_research as core
from myra_app import delivery_intelligence as intel
from myra_app.watchlist_rules import parse_symbols

DB=core.DB


def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS trade_plans (
        id TEXT PRIMARY KEY,ticker TEXT NOT NULL,created TEXT NOT NULL,
        start_date TEXT NOT NULL,entry REAL NOT NULL,stop REAL NOT NULL,
        target REAL NOT NULL,horizon INTEGER NOT NULL
    )""")


def plan_levels(entry,stop,target,horizon):
    if any(not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) for x in (entry,stop,target)):
        raise ValueError("Enter finite prices.")
    if not 0<stop<entry<target or horizon not in (5,10):
        raise ValueError("Require stop below entry, target above entry, and 5 or 10 sessions.")
    return round((target-entry)/(entry-stop),2)


def close_status(close,entry,stop,target,elapsed,horizon,current):
    if close is None or not current:
        return "Price needs refresh"
    if close<=stop:
        return "Below stop reference"
    if close>=target:
        return "Above target reference"
    if elapsed>=horizon:
        return "Review: holding window elapsed"
    if close>=entry:
        return "At or above entry reference"
    return "Below entry reference"


def create(payload,db=DB):
    tickers,bad=parse_symbols(str(payload.get("ticker","")))
    if len(tickers)!=1 or bad:
        raise ValueError("Enter exactly one valid stock ticker.")
    entry,stop,target,horizon=(payload.get(k) for k in ("entry","stop","target","horizon"))
    rr=plan_levels(entry,stop,target,horizon)
    ticker=tickers[0]
    rows,source=intel.bars_for(ticker,db,65)
    if not rows:
        raise ValueError("No local prices for this stock; refresh first.")
    from myra_app.delivery_watchlist import add
    add(ticker,db)
    ident=uuid.uuid4().hex
    with closing(market.connect(db)) as conn:
        init(conn)
        if conn.execute("SELECT COUNT(*) FROM trade_plans").fetchone()[0]>=200:
            raise ValueError("Remove an old plan before adding more.")
        with conn:
            conn.execute("INSERT INTO trade_plans VALUES (?,?,?,?,?,?,?,?)",
                         (ident,ticker,market.now().isoformat(),rows[-1][0],entry,stop,target,horizon))
    return {"id":ident,"reward_to_risk":rr}


def delete(ident,db=DB):
    with closing(market.connect(db)) as conn:
        init(conn)
        with conn:
            conn.execute("DELETE FROM trade_plans WHERE id=?",(ident,))


def list_plans(db=DB):
    from myra_app.delivery_watchlist import expected_session
    expected=expected_session()
    with closing(market.connect(db)) as cache, closing(core.ro("myra_technical.db",db)) as tech:
        init(cache)
        result=[]
        for p in cache.execute("SELECT * FROM trade_plans ORDER BY created DESC").fetchall():
            item=dict(p)
            rows,source=intel.bars_for(p["ticker"],db,1260,(tech,cache))
            last=rows[-1] if rows else None
            close=core.positive(last[4]) if last else None
            price_date=last[0] if last else None
            elapsed=sum(r[0]>p["start_date"] for r in rows)
            current=bool(price_date and expected and price_date==expected)
            item.update(close=close,price_date=price_date,source=source,elapsed=elapsed,
                        reward_to_risk=plan_levels(p["entry"],p["stop"],p["target"],p["horizon"]),
                        status=close_status(close,p["entry"],p["stop"],p["target"],elapsed,p["horizon"],current))
            result.append(item)
        return {"plans":result,"expected_session":expected,
                "note":"Reference levels evaluated on latest stored daily close only. These are not executed trades, order fills, stop orders or alerts for intraday crossings. Review dates and actual prices."}
