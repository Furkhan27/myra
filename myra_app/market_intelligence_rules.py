"""Release 1 research rules. Pure calculations, no orders or model calls."""
from datetime import date
from math import isfinite
from statistics import mean


def number(v):
    try:
        v = float(v)
        return v if isfinite(v) else None
    except (ValueError, TypeError, OverflowError):
        return None


def positive(v):
    v = number(v)
    return v if v is not None and v > 0 else None


def rounded(v):
    return round(v, 2) if v is not None else None


def relative_return(rows, benchmark, sessions=20):
    """Compare identical start/end sessions, never forward-fill missing dates."""
    if len(rows) <= sessions:
        return None
    first,last=rows[-sessions-1],rows[-1]
    a,b=positive(first[4]),positive(last[4])
    x,y=positive(benchmark.get(first[0])),positive(benchmark.get(last[0]))
    if None in (a,b,x,y):
        return None
    return (b/a-y/x)*100


def swing_context(rows, features, benchmark, expected, sector_return=None):
    """Provisional daily breakout/pullback screen. References, not forecasts."""
    f=features or {}
    close=positive(f.get("close"))
    prior=rows[-21:-1]
    highs=[positive(r[2]) for r in prior]
    lows=[positive(r[3]) for r in rows[-10:]]
    resistance=max(highs) if len(highs)==20 and None not in highs else None
    support=min(lows) if len(lows)==10 and None not in lows else None
    distance=(close/resistance-1)*100 if close and resistance else None
    rs=relative_return(rows,benchmark)
    sector=number(sector_return)
    excess_sector=number(f.get("return20"))
    excess_sector=excess_sector-sector if excess_sector is not None and sector is not None else None
    atr=positive(f.get("atr_pct"))
    risk=close*atr/100 if close and atr else None
    entry=resistance if close and resistance and close<resistance else close
    stop=max(support,entry-2*risk) if support and entry and risk else None
    if stop is not None and (stop>=entry or (entry-stop)/entry<0.005):
        stop=None
    target=entry+2*(entry-stop) if entry and stop else None
    def at_least(key,level):
        v=number(f.get(key))
        return None if v is None else v>=level
    checks={
        "Uptrend: price above 20- and 50-day averages":(f.get("checks") or {}).get("Close above SMA20 above SMA50"),
        "Positive week and month": None if None in (number(f.get("return5")),number(f.get("return20"))) else f["return5"]>0 and f["return20"]>0,
        "Trading volume at least normal":at_least("volume_ratio",1),
        "Typical daily traded value at least ₹5 crore":at_least("turnover_cr",5),
        "Typical daily price range no more than 5%":None if atr is None else atr<=5,
        "Outperforming NIFTY 50 over 20 sessions":None if rs is None else rs>0,
        "Within 3% of the prior 20-session high":None if distance is None else -3<=distance<=3,
        "Valid technical stop reference":None if risk is None or support is None else stop is not None,
    }
    current=bool(expected and rows and rows[-1][0]==expected)
    # Sector context and delivery are useful corroboration, not mandatory for BSE.
    delivery=number(f.get("delivery_change_pp"))
    if not current or any(v is None for v in checks.values()):
        status="More market data needed"
    elif all(v is True for v in checks.values()):
        status="Review swing setup"
    else:
        status="Wait for setup"
    return {"status":status,"current":current,"checks":[{"label":k,"passed":v} for k,v in checks.items()],
            "score":sum(v is True for v in checks.values()),"observed":sum(v is not None for v in checks.values()),
            "relative_nifty_pp":rounded(rs),"relative_sector_pp":rounded(excess_sector),
            "sector_median_return20":rounded(sector),"delivery_change_pp":delivery,
            "setup":"Breakout" if distance is not None and distance>0 else "Near resistance" if distance is not None and distance>=-3 else "No nearby breakout",
            "distance_to_high_pct":rounded(distance),"resistance":rounded(resistance),"support":rounded(support),
            "entry_reference":rounded(entry),"stop_reference":rounded(stop),"target_reference":rounded(target),
            "reference_note":"Illustrative technical levels; 2:1 reward/risk before costs if a stop is available. No predicted target or execution."}


def annual_series(rows, key):
    result={}
    for row in rows or []:
        try:
            d=date.fromisoformat(str(row["period_end"]))
        except (KeyError,ValueError,TypeError):
            continue
        result[d]=number(row.get(key))
    return sorted(result.items())


def cagr(rows,key):
    series=annual_series(rows,key)
    # Older provider placeholders need not invalidate a complete recent sequence.
    while series and series[0][1] is None:
        series=series[1:]
    if len(series)<3:
        return None
    if any(not 300<=(b[0]-a[0]).days<=430 for a,b in zip(series,series[1:])):
        return None
    first,last=series[0],series[-1]
    if not positive(first[1]) or not positive(last[1]) or any(v is None or v<=0 for _,v in series):
        return None
    years=(last[0]-first[0]).days/365.2425
    return ( (last[1]/first[1])**(1/years)-1)*100


def financial_context(evidence, sector=None, today=None):
    """Annual statement trends and a clearly defined approximate ROCE."""
    e=evidence or {}
    annual=e.get("statements") or {}
    inc,bal,cf=(annual.get(k,[]) for k in ("income","balance","cash_flow"))
    revenue=cagr(inc,"Total Revenue")
    earnings=cagr(inc,"Net Income")
    cash=annual_series(cf,"Free Cash Flow")
    operating=annual_series(cf,"Operating Cash Flow")
    income=annual_series(inc,"Operating Income")
    assets=dict(annual_series(bal,"Total Assets"))
    liabilities=dict(annual_series(bal,"Current Liabilities"))
    roce=None
    if len(income)>=2:
        dates=[d for d,_ in income[-2:]]
        capital=[assets[d]-liabilities[d] for d in dates if assets.get(d) is not None and liabilities.get(d) is not None]
        if len(capital)==2 and min(capital)>0 and income[-1][1] is not None:
            roce=income[-1][1]/mean(capital)*100
    periods=annual_series(inc,"Total Revenue")
    latest=periods[-1][0] if periods else None
    today=today or date.today()
    fresh=bool(latest and 0<=(today-latest).days<=550)
    financial=sector in ("Financial Services","Financials","Financial")
    currency=e.get("currency")
    # Unknown or different statement currency is unsuitable for this INR-focused comparison.
    if currency!="INR":
        fresh=False
    def check(v,minimum):
        return None if v is None else v>=minimum
    def positive_three(series):
        if len(series)<3 or not latest or series[-1][0]!=latest or any(v is None for _,v in series[-3:]):
            return None
        if any(not 300<=(b[0]-a[0]).days<=430 for a,b in zip(series[-3:],series[-2:])):
            return None
        return all(v>0 for _,v in series[-3:])
    checks={"Annual revenue CAGR at least 5%":check(revenue,5),
            "Annual earnings CAGR at least 5%":check(earnings,5)}
    if not financial:
        checks.update({"Positive operating cash flow in last 3 annual periods":positive_three(operating),
                       "Positive free cash flow in last 3 annual periods":positive_three(cash),
                       "Approximate ROCE at least 12%":check(roce,12)})
    status="More research needed" if not fresh or any(v is None for v in checks.values()) else "Financial trends pass" if all(checks.values()) else "Financial trend filters not met"
    return {"status":status,"annual_periods":len(periods),"latest_period":latest.isoformat() if latest else None,
            "revenue_cagr_pct":rounded(revenue),"earnings_cagr_pct":rounded(earnings),
            "roce_proxy_pct":rounded(roce) if not financial else None,
            "checks":[{"label":k,"passed":v} for k,v in checks.items()],
            "financial_sector":financial,"note":"Secondary-source annual statements; ROCE proxy = operating income / average(total assets − current liabilities). Cash-flow/ROCE gates omitted for financial companies; bank-specific quality metrics not yet implemented."}
