"""Explain unavailable evidence without changing qualification rules."""
from datetime import timedelta
from math import isfinite

def known(x):
    try:
        return isfinite(float(x))
    except (ValueError,TypeError,OverflowError):
        return False

def describe_gaps(price_date,expected,technical,fundamental,sector_pe,extra,now):
    f=fundamental or {}
    swing=extra.get("swing_analysis") or {}
    trends=extra.get("financial_analysis") or {}
    p=[]
    identity=extra.get("identity") or {}
    if identity.get("status") in ("Inactive in catalog","Symbol not verified"):
        p.append(identity["status"])
    if not price_date:
        p.append("No daily prices available")
    elif not expected or price_date!=expected:
        p.append("Latest completed-session price not confirmed")
    if not technical:
        p.append("Insufficient history for technical averages")
    p.extend(r["label"] for r in swing.get("checks",[]) if r.get("passed") is None)
    q=[]
    if identity.get("status") in ("Inactive in catalog","Symbol not verified"):
        q.append(identity["status"])
    if not f.get("last_updated") or str(f["last_updated"])[:10]<(now.date()-timedelta(days=45)).isoformat():
        q.append("Fundamental snapshot missing or stale")
    labels={"roe":"Return on equity","sales_growth":"Revenue growth","profit_growth":"Earnings growth","pe":"P/E ratio","eps":"Earnings per share"}
    if f.get("sector") not in ("Financial Services","Financials","Financial"):
        labels["debt_to_equity"]="Debt/equity"
    q.extend(label+" unavailable" for k,label in labels.items() if not known(f.get(k)))
    if sector_pe is None:
        q.append("Sector valuation comparison unavailable")
    if not trends.get("latest_period"):
        q.append("Annual financial statements unavailable")
    elif trends.get("status")=="More research needed":
        q.append("Statement coverage or reporting period insufficient")
    if trends.get("financial_sector"):
        q.append("Bank-specific financial quality metrics not yet implemented")
    q.extend(r["label"] for r in trends.get("checks",[]) if r.get("passed") is None)
    return {"price_gaps":list(dict.fromkeys(p)),"quality_gaps":list(dict.fromkeys(q))}
