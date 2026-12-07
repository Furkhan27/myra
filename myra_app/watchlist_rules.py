"""Pure, deterministic watchlist rules. No data access or order execution."""
import re
from datetime import datetime, timedelta

TICKER = re.compile(r"^[A-Z0-9&_-]{1,40}\.(NS|BO)$")
MAX_WATCH = 500


def parse_symbols(text):
    """Accept NSE symbols, Yahoo tickers, or NSE:/BSE: exchange prefixes."""
    accepted, rejected = [], []
    for value in re.split(r"[\s,;]+", text.strip().upper()):
        if not value or value in ("SYMBOL", "TICKER"):
            continue
        raw = value
        if value.startswith("NSE:"):
            value = value[4:] + ".NS"
        elif value.startswith("BSE:"):
            value = value[4:] + ".BO"
        elif "." not in value:
            value += ".NS"
        if not TICKER.fullmatch(value) or (value.endswith(".BO") and not value[:-3].isdigit()):
            rejected.append(raw)
        elif value not in accepted:
            accepted.append(value)
    return accepted, rejected


def assess(technical, fundamental, price_date, expected_date, now, sector_pe=None):
    """Do not convert missing information or stale prices into positive signals."""
    from math import isfinite
    def num(value):
        try:
            v = float(value)
            return v if isfinite(v) else None
        except (TypeError, ValueError, OverflowError):
            return None
    def ge(value, threshold):
        v = num(value)
        return v is not None and v >= threshold

    t, f = technical or {}, fundamental or {}
    checks = t.get("checks") or {}
    current = bool(price_date and expected_date and price_date >= expected_date)
    risk = num(t.get("atr_pct"))
    trend = checks.get("Close above SMA20 above SMA50") is True
    gates = [
        ("Price above short- and medium-term averages", trend),
        ("Positive week and month", ge(t.get("return5"), 0.01) and ge(t.get("return20"), 0.01)),
        ("Normal or higher trading volume", ge(t.get("volume_ratio"), 1)),
        ("Typical daily traded value at least ₹5 crore", ge(t.get("turnover_cr"), 5)),
        ("Typical daily price range at most 5%", risk is not None and 0 < risk <= 5),
    ]
    if not current or not technical:
        swing = "Data needs refresh"
    elif all(passed for _, passed in gates):
        swing = "Review swing setup"
    else:
        swing = "Wait for setup"
    stamp = f.get("last_updated")
    fresh = bool(stamp and str(stamp)[:10] >= (now.date()-timedelta(days=45)).isoformat())
    keys = ("roe", "sales_growth", "profit_growth", "pe", "eps")
    known = all(num(f.get(k)) is not None for k in keys)
    financial = f.get("sector") in ("Financial Services", "Financials", "Financial")
    debt = num(f.get("debt_to_equity"))
    def maybe_ge(value,threshold):
        v=num(value)
        return None if v is None else v>=threshold
    def both(a,b):
        return None if a is None or b is None else a and b
    long_checks = [
        ("Return on equity at least 12%", maybe_ge(f.get("roe"), 12)),
        ("Revenue and earnings growing at least 5%", both(maybe_ge(f.get("sales_growth"),5),maybe_ge(f.get("profit_growth"),5))),
        ("Positive earnings and valuation multiple", both(maybe_ge(f.get("eps"),0.000001),maybe_ge(f.get("pe"),0.000001))),
        ("Debt reasonable or financial-sector exception", True if financial else None if debt is None else 0 <= debt <= 1.5),
        ("P/E no more than 1.5 times sampled sector median", None if sector_pe is None or num(f.get("pe")) is None else 0.000001 <= num(f.get("pe")) <= 1.5*sector_pe),
    ]
    if not fresh or not known or sector_pe is None or (not financial and debt is None):
        long = "More research needed"
    elif all(passed for _,passed in long_checks):
        long = "Review long-term quality"
    else:
        long = "Quality filters not met"
    return {"swing_status":swing,"long_status":long,"fresh_price":current,
            "swing_checks":[{"label":label,"passed":passed} for label,passed in gates],
            "quality_checks":[{"label":label,"passed":passed} for label,passed in long_checks]}
