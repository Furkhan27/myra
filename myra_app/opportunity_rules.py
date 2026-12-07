"""Release 3 experimental, causal daily setup rules. No orders or forecasts."""
from statistics import mean,median
from math import isfinite
from datetime import date,timedelta
from myra_app.quant_rules import candle

VERSION="r3-early-opportunities-v1"
STRATEGIES={"prebreakout":"Pre-breakout","pullback":"Pullback","accumulation":"Accumulation proxy","reversal":"Reversal","catalyst":"Filing catalyst"}
PRICE_STRATEGIES=tuple(k for k in STRATEGIES if k!="catalyst")
def pct(a,b):
    return (a/b-1)*100
def entry_allowed(signal_close,entry_open):
    """Avoid chasing opening gaps; applies only to experimental simulation."""
    return bool(signal_close and entry_open and abs(pct(entry_open,signal_close))<=3)

def regime(idx,as_of):
    values=[v for d,v in sorted(idx.items()) if d<=as_of and isinstance(v,(int,float)) and isfinite(v) and v>0] if as_of else []
    if len(values)<50 or as_of not in idx:return {"label":"Unknown","return20":None}
    c=values[-1]; ma=mean(values[-50:])
    return {"label":"Supportive" if c>=ma and c>=values[-21] else "Weak" if c<ma and c<values[-21] else "Mixed","return20":round(pct(c,values[-21]),2)}
def evaluate(rows,idx,expected,filings=()):
    """Use only observations at or before the completed signal session.
    A match is a research setup, not a verified execution signal.
    """
    result={"version":VERSION,"status":"Incomplete data","matches":[],"missing":[],"checks":[],"as_of":expected,"metrics":{}}
    if not expected or not rows or rows[-1][0]!=expected:
        result["missing"].append("Latest completed-session price unavailable")
        return result
    rows=rows[-65:]
    if len(rows)<65:
        result["missing"].append("65 daily observations required")
        return result
    if any(candle(r) is None for r in rows):
        result["missing"].append("Invalid or zero-volume daily candle in 65-session history")
        return result
    if any(r[0]>=s[0] for r,s in zip(rows,rows[1:])):
        result["missing"].append("Daily observations not unique and chronological")
        return result
    sessions=sorted(d for d in idx if rows[0][0]<=d<=expected)
    if not sessions or sessions!=[r[0] for r in rows]:
        result["missing"].append("Incomplete aligned benchmark/trading-session history")
        return result
    cs=[r[4] for r in rows]; hs=[r[2] for r in rows]; ls=[r[3] for r in rows]; vs=[r[5] for r in rows]
    c=cs[-1]; ma20=mean(cs[-20:]); ma50=mean(cs[-50:]); ret5=pct(c,cs[-6]); ret20=pct(c,cs[-21])
    tr=[max(h-l,abs(h-p),abs(l-p)) for h,l,p in zip(hs[1:],ls[1:],cs[:-1])]
    atr=mean(tr[-14:]); atrpct=atr/c*100; turnover=median([p*v for p,v in zip(cs[-20:],vs[-20:])])/1e7
    high=max(hs[-21:-1]); distance=pct(c,high); ext=pct(c,ma20); vr=vs[-1]/mean(vs[-21:-1])
    benchmark=regime(idx,expected)
    if benchmark["return20"] is None:
        result["missing"].append("Benchmark trend unavailable");return result
    relative=ret20-benchmark["return20"]
    compression=mean(tr[-5:])/max(mean(tr[-20:-5]),1e-9)
    range10=pct(max(hs[-10:]),min(ls[-10:]))
    prior_high=max(hs[-41:-5]); drawdown=pct(c,prior_high)
    result["metrics"]={k:round(v,2) for k,v in {"close":c,"return5":ret5,"return20":ret20,"extension_pct":ext,"atr_pct":atrpct,"turnover_cr":turnover,"distance_pct":distance,"volume_ratio":vr,"relative_nifty_pp":relative,"compression":compression}.items()}
    result["regime"]=benchmark
    checks={"Median daily traded value ≥ ₹5 Cr":turnover>=5,"Daily ATR between 0.3% and 5%":.3<=atrpct<=5,
        "No chase: weekly gain ≤ 7%":ret5<=7,"No chase: monthly gain ≤ 20%":ret20<=20,
        "No chase: price ≤ 6% above SMA20":ext<=6,"No chase: daily gain ≤ 4%":pct(c,cs[-2])<=4}
    result["checks"]=[{"label":k,"passed":v} for k,v in checks.items()]
    if not all(checks.values()):
        result["status"]="Extended / avoid chasing" if any(not v for k,v in checks.items() if k.startswith("No chase")) else "No qualifying setup"
        return result
    trend=c>=ma50 and ma20>=ma50
    delivery=[r[6] for r in rows[-20:] if len(r)>6 and isinstance(r[6],(int,float)) and isfinite(r[6]) and 0<=r[6]<=100]
    delivery_change=mean(delivery[-5:])-mean(delivery[:-5]) if len(delivery)==20 else None
    result["metrics"]["delivery_change_pp"]=round(delivery_change,2) if delivery_change is not None else None
    rules={
      "prebreakout":{"Established uptrend":trend,"Within 0–4% below prior 20-session high":-4<=distance<=0,"Five-day range compression":compression<=.8,"Ten-day range ≤ 8%":range10<=8},
      "pullback":{"Established uptrend":trend,"Recent correction":-7<=ret5<=1,"Near SMA20 support":-2<=ext<=2.5,"Recovery close":cs[-1]>cs[-2] and c>=ls[-1]+.55*(hs[-1]-ls[-1])},
      "accumulation":{"Price stable over five sessions":abs(ret5)<=3,"Volume at least 1.3× prior average":vr>=1.3,"Close in upper portion of daily range":c>=ls[-1]+.65*(hs[-1]-ls[-1]),"Not far below SMA50":c>=ma50*.97},
      "reversal":{"Correction from prior high":-18<=drawdown<=-5,"Recent reclaim of five-day average":c>mean(cs[-5:]) and cs[-2]<=mean(cs[-6:-1]),"Higher close":c>cs[-2],"Not severely below SMA50":c>=ma50*.90},
    }
    # Delivery is corroborating evidence only: same price gates across NSE/BSE and historical sources.
    # Catalyst is a contemporaneous filing review, not an inferred positive news event.
    # Only announcements dated on/before signal session, within past seven calendar days.
    recent=[]
    for filing in filings:
        d=str(filing.get("date","")); title=str(filing.get("title",""))
        try: age=(date.fromisoformat(expected)-date.fromisoformat(d)).days
        except ValueError:continue
        if 0<=age<=7 and filing.get("kind")=="announcement" and any(k in title.lower() for k in ("order","contract","award","financial result","acquisition","agreement")):
            recent.append({"date":d,"title":title,"url":filing.get("url")})
    if recent:
        rules["catalyst"]={"Recent material-topic filing (direction unverified)":True,"Price holding above SMA50":c>=ma50,"Price near SMA20":abs(ext)<=3,"Volume at least normal":vr>=1}
    result["catalyst_coverage"]="Recent cached filing found" if recent else "No qualifying cached announcement; coverage incomplete"
    result["strategy_checks"]={k:[{"label":label,"passed":v} for label,v in checks.items()] for k,checks in rules.items()}
    for key,conditions in rules.items():
        if not all(conditions.values()):continue
        # Reference only: hypothetical next-open entry approximated by last close.
        stop=min(ls[-5:])-.25*atr
        if stop<=0 or stop>=c or not .7<=(c-stop)/c*100<=5:continue
        target=c+2*(c-stop)
        # Prefer tighter risk, compression and modest extension over large past gains.
        score=round(100-5*((c-stop)/c*100)-2*max(ext,0)-max(ret5,0)-2*max(compression-1,0),2)
        result["matches"].append({"strategy":key,"label":STRATEGIES[key],"rank":score,"reference_entry":round(c,2),"reference_stop":round(stop,2),"reference_target":round(target,2),"risk_pct":round((c-stop)/c*100,2),"reward_risk":2,"trigger":round(high,2) if key=="prebreakout" else None,"reasons":list(conditions),"filings":recent if key=="catalyst" else [],"note":"Illustrative close-based reference; backtests enter next open with fixed exits. No execution or forecast."})
    result["risk_distance_pct"]=round((c-(min(ls[-5:])-.25*atr))/c*100,2)
    result["matches"].sort(key=lambda m:(-m["rank"],m["strategy"]))
    result["status"]="Early setup to review" if result["matches"] else "No qualifying setup"
    return result
