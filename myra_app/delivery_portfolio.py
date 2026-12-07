"""Local-only portfolio valuation. Missing prices never become zero P&L."""
from __future__ import annotations

import re
from contextlib import closing
from myra_app import delivery_market as market
from myra_app import delivery_research as core
from myra_app.delivery_intelligence import bars_for


def holding_ticker(holding):
    symbol=str(holding["symbol"]).strip().upper()
    if re.fullmatch(r"[A-Z0-9&_-]{1,40}\.(NS|BO)",symbol):
        return symbol
    if not re.fullmatch(r"[A-Z0-9&_-]{1,40}",symbol):
        return None
    return symbol+(".BO" if "BSE" in str(holding.get("category","")).upper() else ".NS")


def value_holdings(holdings,quotes):
    out=[]
    for h in holdings:
        ticker=holding_ticker(h)
        qty=core.positive(h.get("net_qty"))
        cost=core.positive(h.get("avg_price"))
        if qty is None or cost is None:
            continue
        quote=quotes.get(ticker,{})
        close=core.positive(quote.get("close"))
        invested=qty*cost
        value=qty*close if close is not None else None
        out.append({"symbol":h["symbol"],"ticker":ticker,"category":h.get("category"),
                    "qty":qty,"avg_price":cost,"invested":round(invested,2),
                    "close":close,"price_date":quote.get("date"),"price_source":quote.get("source"),
                    "value":round(value,2) if value is not None else None,
                    "pnl":round(value-invested,2) if value is not None else None})
    covered=[h for h in out if h["value"] is not None]
    covered_value=sum(h["value"] for h in covered)
    covered_cost=sum(h["invested"] for h in covered)
    complete=len(out)==len(holdings) and len(covered)==len(out)
    for h in out:
        h["weight_pct"]=round(h["value"]/covered_value*100,2) if complete and covered_value and h["value"] is not None else None
    weights=sorted((h["weight_pct"] for h in out if h["weight_pct"] is not None),reverse=True)
    return {"holdings":out,"total_holdings":len(holdings),"priced":len(covered),
            "invested":round(sum(h["invested"] for h in out),2),
            "covered_value":round(covered_value,2),
            "total_value":round(covered_value,2) if complete else None,
            "total_pnl":round(covered_value-covered_cost,2) if complete else None,
            "top3_weight_pct":round(sum(weights[:3]),2) if complete and weights else None,
            "note":"Local stored closing prices, not live quotes. Dates may differ across holdings; portfolio totals are unavailable if any price is missing. No broker or network refresh."}


def portfolio(db=core.DB):
    # Reuse the existing portfolio storage; no private data enters sync or AI.
    from myra_app.portfolio_db import get_all_holdings
    holdings=get_all_holdings()
    quotes={}
    with closing(core.ro("myra_technical.db",db)) as tech,closing(market.connect(db)) as cache:
        for h in holdings:
            ticker=holding_ticker(h)
            if not ticker:
                continue
            bars,source=bars_for(ticker,db,2,(tech,cache))
            if bars:
                quotes[ticker]={"close":bars[-1][4],"date":bars[-1][0],"source":source}
            if ticker.endswith(".BO"):
                from myra_app.bse_daily_quotes import quote
                official=quote(cache,ticker)
                if official and (ticker not in quotes or official["date"]>=quotes[ticker]["date"]):quotes[ticker]=official
            if ticker.endswith(".NS"):
                row=cache.execute("SELECT date,close FROM nse_delivery WHERE symbol=? ORDER BY date DESC LIMIT 1",
                                  (ticker[:-3],)).fetchone()
                if row and (ticker not in quotes or row[0]>=quotes[ticker]["date"]):
                    quotes[ticker]={"close":row[1],"date":row[0],"source":"Official NSE report"}
    result=value_holdings(holdings,quotes)
    from myra_app.delivery_watchlist import expected_session
    expected=expected_session()
    result["expected_session"]=expected
    result["stale_or_missing"]=sum(h["price_date"]!=expected or not expected for h in result["holdings"])
    result["largest_weight_pct"]=max((h["weight_pct"] for h in result["holdings"] if h["weight_pct"] is not None),default=None)
    return result
