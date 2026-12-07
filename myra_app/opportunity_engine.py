"""Release 3 read-only discovery and watchlist research."""
from contextlib import closing
from collections import Counter,defaultdict
from statistics import median
from myra_app import delivery_research as core,delivery_market as market,delivery_intelligence as intel,release1_data as data
from myra_app.opportunity_rules import evaluate,regime,VERSION,STRATEGIES
from myra_app.vantage_progress import report
from myra_app import price_integrity as integrity
DB=core.DB

def filing_map(cache):
    data.init(cache)
    out={}
    for r in cache.execute("SELECT symbol,kind,date,title,url FROM release1_filings WHERE kind='announcement' ORDER BY date DESC"):
        out.setdefault(r[0]+".NS",[]).append(dict(r))
    return out

def screen(db=DB,watch_only=False):
    from myra_app.delivery_watchlist import expected_session,tickers
    expected=expected_session()
    with closing(market.connect(db)) as cache,closing(core.ro("myra_technical.db",db)) as tech,closing(core.ro("myra_valuation.db",db)) as val:
        idx=data.benchmark(cache)
        filings=filing_map(cache)
        if watch_only:items=[{"ticker":t,"symbol":t[:-3]} for t in tickers(cache)]
        else:items=intel.listed(db)
        candidates=[]; diagnostics=Counter(); counts=Counter(); sectors=defaultdict(list)
        for j,item in enumerate(items):
            if not watch_only:report(5+int(90*j/max(1,len(items))),"Screening early setups",f"{j}/{len(items)}")
            t=item["ticker"]; rows,source=intel.bars_for(t,db,65,(tech,cache))
            a=integrity.protect(evaluate(rows,idx,expected,filings.get(t,[])),integrity.assess(rows,expected,integrity.official_quote(cache,t)))
            identity=data.identity(cache,t,bool(rows))
            if identity["status"] in ("Inactive in catalog","Symbol not verified"):
                a.update(status="Incomplete data",matches=[],missing=a["missing"]+[identity["status"]])
            sector=intel.fundamentals_for(t,db,(val,cache)).get("sector")
            if sector and a["metrics"].get("return20") is not None:
                sectors[sector].append(a["metrics"]["return20"])
            diagnostics[a["status"]]+=1
            for m in a["matches"]:counts[m["strategy"]]+=1
            if a["matches"] or watch_only:
                candidates.append({**item,**a,"sector":sector,"source":source,"name":identity.get("name") or item.get("symbol")})
        candidates.sort(key=lambda r:(-max((m["rank"] for m in r["matches"]),default=-1),r["ticker"]))
        return {"version":VERSION,"as_of":expected,"regime":regime(idx,expected),"universe":len(items),"sector_context":sorted([{"sector":k,"median_return20":round(median(v),2),"sample":len(v)} for k,v in sectors.items() if len(v)>=5],key=lambda r:-r["median_return20"]),"counts":dict(counts),"diagnostics":dict(diagnostics),"strategies":STRATEGIES,"candidates":candidates,
                "note":"Experimental rules, not validated profitable signals. Catalyst filings are topic flags, not positive sentiment; BSE filing coverage absent. Rank is a heuristic, not probability."}
