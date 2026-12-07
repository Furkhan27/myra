"""Versioned cash equity simulation primitives; no network or orders."""
import math
import random
from statistics import mean

VERSION="r1-momentum-fixed-risk-v1"

def finite(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (TypeError,ValueError,OverflowError):
        return None

def validate(horizon,stop,target,fee,slippage):
    if horizon not in (5,10) or any(finite(v) is None for v in (stop,target,fee,slippage)):
        raise ValueError("Invalid horizon or percentages.")
    if not 0<stop<=30 or not 0<target<=100 or not 0<=fee<=2 or not 0<=slippage<=2:
        raise ValueError("Stop 0–30%, target 0–100%, fee and slippage 0–2% per side.")

def candle(row):
    if not row or len(row)<6:
        return None
    o,h,l,c,v=(finite(x) for x in row[1:6])
    if None in (o,h,l,c,v) or min(o,h,l,c,v)<=0 or h<max(o,c,l) or l>min(o,c):
        return None
    return o,h,l,c

def enter(bar,stop,target,slippage):
    o=bar[0]
    buy=o*(1+slippage/100)
    return buy,buy*(1-stop/100),buy*(1+target/100)

def exit_bar(bar,stop,target,expired=False):
    o,h,l,c=bar
    if o<=stop:
        return "gap_stop",o
    if o>=target:
        return "target",target  # conservative, no favorable gap improvement
    if l<=stop:
        return "stop",stop  # stop first when both touched
    if h>=target:
        return "target",target
    if expired:
        return "timeout",c
    return None

def sale(raw,slippage,fee):
    return raw*(1-slippage/100)*(1-fee/100)

def cost(buy,fee):
    return buy*(1+fee/100)

def trade(rows,horizon,stop,target,fee,slippage):
    """Requires aligned horizon slots and valid candles until exit; models adverse gaps."""
    if len(rows)!=horizon:
        return None
    bars=[candle(r) for r in rows]
    if bars[0] is None:
        return None
    buy,lo,hi=enter(bars[0],stop,target,slippage)
    for i,bar in enumerate(bars):
        if bar is None:
            return None  # Unknown while exposed; later missing data after a known exit is irrelevant.
        outcome=exit_bar(bar,lo,hi,i==horizon-1)
        if outcome:
            reason,raw=outcome
            net=sale(raw,slippage,fee)
            return {"entry_date":rows[0][0],"exit_date":rows[i][0],
                    "entry":buy,"exit":raw*(1-slippage/100),"reason":reason,
                    "net_pct":100*(net/cost(buy,fee)-1),"sessions":i+1}
    raise AssertionError("Missing time exit")

def stats(trades):
    xs=[r["net_pct"] for r in trades]
    n=len(xs)
    wins=sum(x>0 for x in xs)
    gains=sum(x for x in xs if x>0)
    losses=-sum(x for x in xs if x<0)
    return {"trades":n,"win_rate":round(wins/n*100,2) if n else None,
            "mean_net_pct":round(mean(xs),3) if n else None,
            "worst_net_pct":round(min(xs),3) if n else None,
            "profit_factor":round(gains/losses,3) if losses else None,
            "counts":{k:sum(r["reason"]==k for r in trades) for k in ("target","stop","gap_stop","timeout")}}

def bootstrap(trades):
    """Moving-block resampling, preserving short streaks. Not a prediction."""
    xs=[r["net_pct"] for r in trades]
    if len(xs)<20:
        return None
    rng=random.Random(42)
    n=len(xs); block=min(5,n)
    means=[]
    for _ in range(1000):
        sample=[]
        while len(sample)<n:
            i=rng.randrange(n-block+1)
            sample.extend(xs[i:i+block])
        means.append(mean(sample[:n]))
    means.sort()
    return {"mean_95_pct":[round(means[25],3),round(means[974],3)],"samples":1000,
            "block_length":block,"note":"Historical block resampling of net outcomes; regime change, dependence and survivor bias remain."}
