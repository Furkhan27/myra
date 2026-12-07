"""Release 2: chronological fixed-rule historical replay and cash portfolio test."""
from contextlib import closing
from collections import defaultdict
from threading import Lock
from myra_app.vantage_progress import report
from myra_app import delivery_research as core, delivery_market as market
from myra_app import delivery_intelligence as intel, release1_data as data
from myra_app.market_intelligence_rules import swing_context
from myra_app import quant_rules as q

DB=core.DB
PORTFOLIO_LOCK=Lock()

def history(ticker,tech,cache,db=DB):
    # Select a whole vendor series, never combine prices. Prefer long EOD2 for
    # historical tests rather than a more recent but much shorter vendor cache.
    local=tech.execute("""SELECT date,open,high,low,close,volume,delivery_pct FROM technical_data
        WHERE symbol=? ORDER BY date DESC LIMIT 1260""",(ticker[:-3],)).fetchall() if ticker.endswith(".NS") else []
    vendor=cache.execute("SELECT date,open,high,low,close,volume,NULL FROM prices WHERE ticker=? ORDER BY date DESC LIMIT 1260",(ticker,)).fetchall()
    from myra_app.vantage_eod2 import recent
    updated=recent(cache,ticker,1260)
    if updated and (not local or updated[-1][0]>=local[0][0]):
        local=list(reversed(updated));local_source="EOD2 local revision"
    else:local_source="EOD2"
    rows,source=(local,local_source) if len(local)>=len(vendor) and local else (vendor,"Yahoo daily cache")
    return list(reversed([tuple(r) for r in rows])),source

def signals(rows,idx,start=None,strategy="baseline"):
    from myra_app.opportunity_rules import PRICE_STRATEGIES,evaluate
    if strategy not in ("baseline",*PRICE_STRATEGIES):
        raise ValueError("Filing catalyst lacks a point-in-time archive; historical validation is unavailable.")
    days=sorted(idx)
    positions={d:i for i,d in enumerate(days)}
    out={}
    for i in range(64,len(rows)):
        if rows[i][0] not in idx or (start is not None and rows[i][0]<start):
            continue
        window=rows[i-64:i+1]
        if strategy=="baseline":
            a=swing_context(window,intel.metrics(window),idx,window[-1][0])
            if a["status"]=="Review swing setup":
                out[window[-1][0]]=a["relative_nifty_pp"]
        else:
            end=positions[window[-1][0]]+1
            subset={d:idx[d] for d in days[max(0,end-65):end]}
            a=evaluate(window,subset,window[-1][0])
            match=next((m for m in a["matches"] if m["strategy"]==strategy),None)
            if match:out[window[-1][0]]=match["rank"]
    return out

def split_sessions(idx):
    days=sorted(d for d,v in idx.items() if core.positive(v))
    if len(days)<100:
        raise ValueError("At least 100 benchmark sessions required; run normal data synchronization.")
    return days,int(len(days)*.7)

def sample(rows,idx,days,start,end,horizon,stop,target,fee,slippage,strategy='baseline'):
    from myra_app.opportunity_rules import entry_allowed
    lookup={r[0]:r for r in rows}
    sig=signals(rows,idx,strategy=strategy)
    trades=[]; missing=0; i=start
    while i+horizon<end:
        if days[i] not in sig:
            i+=1;continue
        window=[lookup.get(d) for d in days[i+1:i+1+horizon]]
        if strategy!='baseline' and q.candle(window[0]) and not entry_allowed(lookup[days[i]][4],window[0][1]):
            i+=1;continue
        result=q.trade(window,horizon,stop,target,fee,slippage)
        if result is None:
            missing+=1;i+=1;continue
        trades.append({**result,"signal_date":days[i]})
        i+=result["sessions"]+1
    return trades,missing

def replay(ticker,horizon=5,stop=3,target=6,fee=.2,slippage=.1,db=DB,strategy='baseline'):
    q.validate(horizon,stop,target,fee,slippage)
    with closing(core.ro("myra_technical.db",db)) as tech,closing(market.connect(db)) as cache:
        idx=data.benchmark(cache)
        rows,source=history(ticker,tech,cache,db)
    if not rows:
        raise ValueError("No stored historical prices for this ticker.")
    # Only use overlap of price and benchmark range; keep pre-range warmup.
    idx={d:v for d,v in idx.items() if rows[0][0]<=d<=rows[-1][0]}
    days,cut=split_sessions(idx)
    report(15,"Testing earlier sample")
    first,m1=sample(rows,idx,days,0,cut,horizon,stop,target,fee,slippage,strategy)
    report(55,"Testing historical holdout")
    later,m2=sample(rows,idx,days,cut,len(days),horizon,stop,target,fee,slippage,strategy)
    report(90,"Summarizing outcomes")
    return {"ticker":ticker,"strategy":strategy,"version":q.VERSION if strategy=="baseline" else "r3-early-opportunities-v1/"+strategy,"source":source,"first_date":days[0],"last_date":days[-1],
            "split_date":days[cut],"earlier":q.stats(first),"holdout":q.stats(later),
            "windows":len(first)+len(later),"counts":q.stats(first+later)["counts"],
            "missing_windows":m1+m2,"bootstrap":q.bootstrap(later),"recent_trades":later[-20:],
            "method":("Exact Release 1 price setup gates" if strategy=="baseline" else "Experimental Release 3 "+strategy+" gates")+", fixed percentage stop/target after next-session open, 70/30 chronological split, no overlap per stock. No sector/fundamental lookahead.",
            "warning":"Historical holdout, not untouched prospective evidence. Current surviving listings, adjusted prices, omitted dividends/rights, costs and incomplete windows can bias results. No profitability claim."}

def validate_portfolio(horizon,stop,target,fee,slippage,capital,max_positions,risk_pct):
    q.validate(horizon,stop,target,fee,slippage)
    if not core.positive(capital) or not 1000<=capital<=1e9 or max_positions not in range(1,11) or not core.positive(risk_pct) or risk_pct>2:
        raise ValueError("Capital ₹1,000–1 billion; 1–10 positions; risk 0–2% per trade.")

def portfolio(db=DB,horizon=5,stop=3,target=6,fee=.2,slippage=.1,capital=100000,max_positions=5,risk_pct=1,strategy='baseline',prepared=None,risk_basis=None):
    validate_portfolio(horizon,stop,target,fee,slippage,capital,max_positions,risk_pct)
    if prepared is not None:
        idx,days,cut,candidates,bars,sources,universe=prepared
    else:
        idx,days,cut,candidates,bars,sources,universe=prepare_portfolio(db,strategy)
    return simulate_portfolio(idx,days,cut,candidates,bars,sources,universe,horizon,stop,target,fee,slippage,capital,max_positions,risk_pct,strategy,risk_basis)

def prepare_portfolio(db,strategy):
    # Current NIFTY 500 (survivor-biased); test fixed rules only on later 30%.
    with closing(core.ro("myra_technical.db",db)) as tech,closing(market.connect(db)) as cache:
        idx=data.benchmark(cache)
        days,cut=split_sessions(idx)
        candidates=defaultdict(list); bars={}; sources=defaultdict(int)
        universe=core.universe(db)
        for j,s in enumerate(universe):
            report(5+int(65*j/max(1,len(universe))),"Screening historical securities",f"{j}/{len(universe)} checked")
            t=s+".NS"
            rows,source=history(t,tech,cache,db)
            if len(rows)<65:continue
            lookup={r[0]:r for r in rows}
            bars[t]=lookup
            sources[source]+=1
            for d,score in signals(rows,idx,days[cut],strategy).items():
                if d>=days[cut]:
                    candidates[d].append((score,t))
    return idx,days,cut,candidates,bars,sources,universe

def simulate_portfolio(idx,days,cut,candidates,bars,sources,universe,horizon,stop,target,fee,slippage,capital,max_positions,risk_pct,strategy,risk_basis=None):
    from myra_app.opportunity_rules import entry_allowed
    gap_skips=0
    cash=capital; positions={}; trades=[]; curve=[{'date':days[cut],'equity':round(capital,2)}]; peak=capital; dd=0; skipped=0
    for i in range(cut+1,len(days)):
        report(70+int(27*(i-cut-1)/max(1,len(days)-cut-1)),"Simulating cash portfolio",f"{i-cut}/{len(days)-cut-1} sessions")
        d,prior=days[i],days[i-1]
        # Size on prior-session marked equity (known before today opens), not initial cash.
        risk_equity=curve[-1]["equity"]
        if risk_basis=="initial" or (risk_basis is None and strategy=="baseline"):risk_equity=capital  # preserve the original comparator
        # Entries before any same-day exits, so cash is never reused intraday.
        if i+horizon<=len(days):
            for _,t in sorted(candidates[prior],key=lambda x:(-x[0],x[1])):
                if len(positions)>=max_positions:break
                if t in positions:continue
                bar=q.candle(bars[t].get(d))
                if not bar:
                    skipped+=1;continue
                if strategy!='baseline' and not entry_allowed(bars[t][prior][4],bar[0]):
                    gap_skips+=1;continue
                buy,lo,hi=q.enter(bar,stop,target,slippage)
                unit=q.cost(buy,fee)
                loss=unit-q.sale(lo,slippage,fee)
                qty=int(min(cash,risk_equity/max_positions)/unit)
                qty=min(qty,int(risk_equity*risk_pct/100/loss)) if loss>0 else 0
                if qty<=0:continue
                cash-=qty*unit
                positions[t]={"qty":qty,"entry":buy,"stop":lo,"target":hi,"start":i,"entry_date":d,"cost":qty*unit}
        for t,p in list(positions.items()):
            bar=q.candle(bars[t].get(d))
            if not bar:
                return {"strategy":strategy,"version":q.VERSION,"incomplete":True,"warning":f"Missing/invalid candle for open position {t} on {d}; no performance statistics published."}
            outcome=q.exit_bar(bar,p["stop"],p["target"],i-p["start"]+1>=horizon)
            if outcome:
                reason,raw=outcome; proceeds=p["qty"]*q.sale(raw,slippage,fee)
                cash+=proceeds
                trades.append({"ticker":t,"entry_date":p["entry_date"],"exit_date":d,"reason":reason,
                    "net_pct":(proceeds/p["cost"]-1)*100,"pnl":proceeds-p["cost"]})
                del positions[t]
        equity=cash+sum(p["qty"]*q.sale(q.candle(bars[t][d])[3],slippage,fee) for t,p in positions.items())
        peak=max(peak,equity);dd=max(dd,(1-equity/peak)*100)
        curve.append({"date":d,"equity":round(equity,2)})
    if positions:
        raise RuntimeError("Unexpected unclosed position")
    return {"strategy":strategy,"risk_basis":risk_basis or ("initial" if strategy=="baseline" else "prior_equity"),"version":q.VERSION if strategy=="baseline" else "r3-early-opportunities-v1/"+strategy,"start":days[cut],"end":days[-1],"universe":len(universe),"loaded":len(bars),
            "sources":dict(sources),"capital":capital,"final_equity":round(cash,2),"net_return_pct":round((cash/capital-1)*100,3),
            "max_drawdown_pct":round(dd,3),"benchmark_return_pct":round((idx[days[-1]]/idx[days[cut]]-1)*100,3),
            "stats":q.stats(trades),"skipped_missing_entry":skipped,"skipped_entry_gaps":gap_skips,"curve":curve,"recent_trades":trades[-30:],
            "warning":("Experimental opening gaps beyond ±3% from signal close are skipped. " if strategy!="baseline" else "")+"Benchmark and strategy chart anchored to initial capital at signal-day close. Current NIFTY 500 membership, not historical membership. Risk basis is reported separately; no leverage, no same-day cash reuse, estimated symmetric costs; index is price-only close-to-close. This historical holdout is not prospective validation."}


# Predeclared alternatives, not a search over arbitrary user-selected thresholds.
WALK_GRID=((5,3,6),(5,4,8),(10,3,6),(10,4,8))


def walk_forward(ticker,fee=.2,slippage=.1,db=DB,strategy='baseline'):
    q.validate(5,3,6,fee,slippage)
    with closing(core.ro("myra_technical.db",db)) as tech,closing(market.connect(db)) as cache:
        idx=data.benchmark(cache)
        rows,source=history(ticker,tech,cache,db)
    if not rows:
        raise ValueError("No stored prices.")
    idx={d:v for d,v in idx.items() if rows[0][0]<=d<=rows[-1][0]}
    days=sorted(d for d,v in idx.items() if core.positive(v))
    if len(days)<378:
        raise ValueError("Walk-forward needs at least 378 aligned benchmark sessions.")
    return walk_windows(rows,idx,days,source,fee,slippage,strategy)


def walk_windows(rows,idx,days,source,fee,slippage,strategy='baseline'):
    """Rolling 252-session selection, nonoverlapping 63-session forward tests."""
    folds=[]; combined=[]
    extra=() if strategy=='baseline' else (strategy,)
    starts=list(range(252,len(days)-62,63))
    for j,start in enumerate(starts):
        report(5+int(90*j/max(1,len(starts))),"Walk-forward validation",f"Window {j+1}/{len(starts)}")
        train_start=start-252
        choices=[]
        for horizon,stop,target in WALK_GRID:
            trades,missing=sample(rows,idx,days,train_start,start,horizon,stop,target,fee,slippage,*extra)
            s=q.stats(trades)
            if s["trades"]>=10 and missing==0:
                choices.append((s["mean_net_pct"],horizon,stop,target,s))
        base={"train_from":days[train_start],"train_to":days[start-1],
              "test_from":days[start],"test_to":days[start+62]}
        if not choices:
            folds.append({**base,"status":"Insufficient training trades"})
            continue
        # Prefer the earlier declared configuration on tied scores.
        best=max(choices,key=lambda v:v[0])
        _,horizon,stop,target,training=best
        if best[0]<=0:
            folds.append({**base,"status":"No positive training mean","training":training})
            continue
        out,missing=sample(rows,idx,days,start,start+63,horizon,stop,target,fee,slippage,*extra)
        combined.extend(out)
        folds.append({**base,"status":"Tested","horizon":horizon,"stop":stop,"target":target,
                      "training":training,"forward":q.stats(out),"missing_windows":missing})
    return {"strategy":strategy,"version":q.VERSION if strategy=="baseline" else "r3-early-opportunities-v1/"+strategy,"source":source,"folds":folds,"aggregate":q.stats(combined),
            "bootstrap":q.bootstrap(combined),
            "note":"Fixed four-configuration grid, rolling 252-session selection, 63-session forward windows, minimum ten training trades and positive training mean. Positions do not cross fold boundaries. Tests are historical, not prospective; missing windows and survivorship may bias estimates."}
