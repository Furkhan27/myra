"""Single common-window, same-assumption comparison. No automatic strategy promotion."""
from collections import defaultdict,Counter
from contextlib import closing
from datetime import timedelta
import json
from myra_app import quant_engine as engine,quant_rules as q,delivery_research as core,delivery_market as market,release1_data as data
from myra_app.opportunity_rules import evaluate,PRICE_STRATEGIES,VERSION
from myra_app.market_intelligence_rules import swing_context
from myra_app.delivery_intelligence import metrics
from myra_app.vantage_progress import report

STRATEGIES=("baseline",*PRICE_STRATEGIES)
DB=core.DB

def evidence_status(row):
    if row.get("incomplete"):return "Incomplete simulation"
    s=row.get("stats",{})
    if s.get("trades",0)<30:return "Insufficient sample"
    if row.get("skipped_missing_entry",0):return "Missing entry data"
    if row["net_return_pct"]<=0 or (s.get("mean_net_pct") or 0)<=0:return "Negative historical result"
    if row["net_return_pct"]<=row["benchmark_return_pct"]:return "Below benchmark"
    return "Positive historical result; prospective validation required"

def compare(horizon=5,stop=3,target=6,fee=.2,slippage=.1,capital=100000,max_positions=5,risk_pct=1,db=DB):
    engine.validate_portfolio(horizon,stop,target,fee,slippage,capital,max_positions,risk_pct)
    assumptions=dict(horizon=horizon,stop=stop,target=target,fee=fee,slippage=slippage,capital=capital,max_positions=max_positions,risk_pct=risk_pct,risk_basis="prior_equity")
    with closing(core.ro("myra_technical.db",db)) as tech,closing(market.connect(db)) as cache:
        idx=data.benchmark(cache)
        days,cut=engine.split_sessions(idx)
        positions={d:i for i,d in enumerate(days)}
        universe=core.universe(db)
        candidates={k:defaultdict(list) for k in STRATEGIES}
        bars={};sources=Counter();excluded=Counter()
        # Same securities and date window across all strategies. Require a full
        # aligned holdout plus warmup rather than silently dropping unavailable histories.
        required=days[max(0,cut-64):]
        for j,s in enumerate(universe):
            report(5+int(68*j/max(1,len(universe))),"Comparing five strategies",f"{j}/{len(universe)} stocks")
            t=s+".NS"
            rows,source=engine.history(t,tech,cache,db)
            lookup={r[0]:r for r in rows}
            if not all(q.candle(lookup.get(d)) for d in required):
                excluded["Missing or invalid warmup/holdout candles"]+=1
                continue
            bars[t]=lookup;sources[source]+=1
            for i in range(64,len(rows)):
                d=rows[i][0]
                if d not in positions or d<days[cut]:continue
                window=rows[i-64:i+1]
                end=positions[d]+1
                sub={k:idx[k] for k in days[max(0,end-65):end]}
                legacy=swing_context(window,metrics(window),sub,d)
                if legacy["status"]=="Review swing setup":
                    candidates["baseline"][d].append((legacy["relative_nifty_pp"],t))
                early=evaluate(window,sub,d)
                for m in early["matches"]:
                    if m["strategy"] in PRICE_STRATEGIES:
                        candidates[m["strategy"]][d].append((m["rank"],t))
    if not bars:raise ValueError("No common complete histories; sync prices before comparison.")
    results=[]
    for j,k in enumerate(STRATEGIES):
        report(75+j*4,"Simulating comparison",k)
        r=engine.simulate_portfolio(idx,days,cut,candidates[k],bars,sources,universe,horizon,stop,target,fee,slippage,capital,max_positions,risk_pct,k,"prior_equity")
        r["evidence_status"]=evidence_status(r)
        results.append(r)
    result={"version":VERSION,"generated":market.now().isoformat(),"from":days[cut],"to":days[-1],
        "universe":len(universe),"common_coverage":len(bars),"excluded":dict(excluded),"assumptions":assumptions,"results":results,
        "note":"Same current NIFTY 500 subset, same historical holdout and sizing for all five strategies. Complete-history selection is itself a retrospective survivorship/coverage bias. Results are diagnostic, not an untouched test or automatic strategy selection. No catalyst backtest without point-in-time filings."}
    with closing(market.connect(db)) as cache:
        market.set_state(cache,"strategy_lab_latest",result)
    return result

def latest(db=DB):
    with closing(market.connect(db)) as cache:return market.get_state(cache,"strategy_lab_latest")
