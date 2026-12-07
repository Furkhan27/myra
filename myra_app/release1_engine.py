"""Shared Release 1 market context for Discover and watchlists."""
from collections import defaultdict
from myra_app.vantage_progress import report
from statistics import median
from contextlib import closing

from myra_app import delivery_research as core,delivery_market as market
from myra_app import delivery_intelligence as intel,release1_data as data
from myra_app.market_intelligence_rules import swing_context,financial_context
from myra_app.watchlist_rules import assess
from myra_app import price_integrity as integrity

DB=core.DB


def session():
    from myra_app.delivery_watchlist import expected_session
    return expected_session()


def context(tech,val,cache,db=DB):
    expected=session()
    idx=data.benchmark(cache)
    peers=defaultdict(list)
    for symbol in core.universe(db):
        ticker=symbol+".NS"
        bars,_=intel.bars_for(ticker,db,65,(tech,cache))
        if not bars or bars[-1][0]!=expected:
            continue
        f=intel.metrics(bars)
        if f is None:
            continue
        sector=intel.fundamentals_for(ticker,db,(val,cache)).get("sector")
        if sector:
            peers[sector].append(f["return20"])
    return expected,idx,{k:median(v) for k,v in peers.items() if len(v)>=5}


def evaluate(ticker,bars,f,tech,val,cache,ctx,db=DB):
    expected,idx,peers=ctx
    metrics=intel.metrics(bars)
    identity=data.identity(cache,ticker,bool(bars))
    swing=swing_context(bars,metrics,idx,expected,peers.get(f.get("sector")))
    financial=financial_context(data.cached(cache,ticker),f.get("sector"),market.now().date())
    if identity["status"] in ("Inactive in catalog","Symbol not verified"):
        swing["status"]="More market data needed"
    from myra_app.opportunity_rules import evaluate as early_evaluate
    filings=[]
    if ticker.endswith(".NS"):
        data.init(cache)
        filings=[dict(r) for r in cache.execute("SELECT kind,date,title,url FROM release1_filings WHERE symbol=? AND kind='announcement' ORDER BY date DESC LIMIT 30",(ticker[:-3],))]
    check=integrity.assess(bars,expected,integrity.official_quote(cache,ticker))
    early=integrity.protect(early_evaluate(bars,idx,expected,filings),check)
    if check["conflict"]:
        swing.update(status="More market data needed",entry_reference=None,stop_reference=None,target_reference=None)
    if identity["status"] in ("Inactive in catalog","Symbol not verified"):
        early.update(status="Incomplete data",matches=[],missing=early["missing"]+[identity["status"]])
    return {"identity":identity,"swing_analysis":swing,"financial_analysis":financial,"opportunity":early}


def quality_status(base,extra):
    if extra["identity"]["status"] in ("Inactive in catalog","Symbol not verified"):
        return "More research needed"
    if base!="Review long-term quality":
        return base
    f=extra["financial_analysis"]
    if f["status"]=="Financial trend filters not met":
        return "Quality filters not met"
    if f["status"]!="Financial trends pass" or f["financial_sector"]:
        return "More research needed"
    return base


def swing_screen(db=DB):
    items=intel.listed(db)
    candidates=[]
    evaluated=0
    with closing(core.ro("myra_technical.db",db)) as tech,closing(core.ro("myra_valuation.db",db)) as val,closing(market.connect(db)) as cache:
        ctx=context(tech,val,cache,db)
        for j,item in enumerate(items):
            report(10+int(87*j/max(1,len(items))),"Screening securities",f"{j}/{len(items)} checked")
            ticker=item["ticker"]
            bars,source=intel.bars_for(ticker,db,65,(tech,cache))
            if not bars or bars[-1][0]!=ctx[0]:
                continue
            f=intel.metrics(bars)
            if not f:
                continue
            evaluated+=1
            sector=intel.fundamentals_for(ticker,db,(val,cache)).get("sector")
            a=swing_context(bars,f,ctx[1],ctx[0],ctx[2].get(sector))
            if a["status"]=="Review swing setup" and not integrity.assess(bars,ctx[0],integrity.official_quote(cache,ticker))["conflict"] and data.identity(cache,ticker,True)["status"]!="Inactive in catalog":
                candidates.append({**item,**f,"source":source,"sector":sector,**a})
    candidates.sort(key=lambda x:(-x["relative_nifty_pp"],-x["return20"],x["ticker"]))
    return {"as_of":ctx[0],"benchmark_date":max(ctx[1],default=None),"universe":len(items),"evaluated":evaluated,
            "matched":len(candidates),"candidates":candidates[:40],
            "method":"Release 1: completed-session trend, liquidity, volatility, normal volume, outperform NIFTY 50, near prior high and valid stop reference. Sector comparison uses a sample of current NIFTY 500 stocks with matching end dates, not a sector index. Provisional rules, not backtested."}


def quality_screen(db=DB):
    # Evaluate current quality snapshots, then independently require multi-year statements.
    items=intel.listed(db)
    candidates=[]
    evaluated=0
    with closing(core.ro("myra_valuation.db",db)) as val,closing(market.connect(db)) as cache:
        import sqlite3
        from myra_app.delivery_watchlist import sector_medians
        val.row_factory=sqlite3.Row
        peers=sector_medians(val,cache)
        for j,item in enumerate(items):
            report(10+int(87*j/max(1,len(items))),"Screening securities",f"{j}/{len(items)} checked")
            ticker=item["ticker"]
            f=intel.fundamentals_for(ticker,db,(val,cache))
            base=assess(None,f,None,None,market.now(),peers.get(f.get("sector")))["long_status"]
            if base!="Review long-term quality":
                continue
            evaluated+=1
            fin=financial_context(data.cached(cache,ticker),f.get("sector"),market.now().date())
            # Require a verified catalog entry or actual local history, not merely a snapshot.
            local_history=False
            if ticker.endswith(".NS"):
                with closing(core.ro("myra_technical.db",db)) as tech:
                    local_history=bool(tech.execute("SELECT 1 FROM technical_data WHERE symbol=? LIMIT 1",(ticker[:-3],)).fetchone())
            extra={"identity":data.identity(cache,ticker,local_history),"financial_analysis":fin}
            if quality_status(base,extra)==base:
                candidates.append({**item,**{k:core.finite(f.get(k)) for k in ("roe","sales_growth","profit_growth","pe","debt_to_equity")},"sector":f.get("sector"),"sector_median_pe":peers.get(f.get("sector")),**fin})
    candidates.sort(key=lambda x:(x["pe"]/x["sector_median_pe"],-x["revenue_cagr_pct"],x["ticker"]))
    return {"universe":len(items),"evaluated":evaluated,"matched":len(candidates),"candidates":candidates[:40],
            "method":"Requires current snapshot quality and valuation filters, at least three annual periods of positive revenue/earnings growth, three years of positive operating and free cash flow and approximate ROCE ≥12%. Financial companies need sector-specific checks and are not classified as quality matches yet. Secondary-source statements; not a verified valuation recommendation."}
