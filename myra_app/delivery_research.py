"""Read-only delivery research; no broker, LLM, portfolio or network access.

Historical replay follows the Day Trader Skill Time Machine concept
(https://github.com/Jakeschincariol/day-trader-skill, MIT), independently
implemented for daily candles and cash-only positions. It is not a forecast.
"""
from __future__ import annotations

import math
import sqlite3
from contextlib import closing
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "myra_app" / "db"


def ro(name, db=DB):
    return sqlite3.connect((Path(db) / name).resolve().as_uri() + "?mode=ro",
                           uri=True, timeout=10)


def finite(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError, OverflowError):
        return None


def positive(value):
    value = finite(value)
    return value if value is not None and value > 0 else None


def market_date(conn):
    return conn.execute("SELECT MAX(date) FROM technical_data").fetchone()[0]


def universe(db=DB):
    # Current official membership; do not treat historical membership as known.
    with closing(ro("myra_metadata.db", db)) as conn:
        return [r[0] for r in conn.execute(
            "SELECT symbol FROM index_constituents WHERE index_name='NIFTY 500' ORDER BY symbol"
        )]


def status(db=DB):
    symbols = universe(db)
    with closing(ro("myra_technical.db", db)) as conn:
        latest = market_date(conn)
        active = conn.execute("SELECT COUNT(DISTINCT symbol) FROM technical_data WHERE date=?",
                              (latest,)).fetchone()[0]
    with closing(ro("myra_valuation.db", db)) as conn:
        rows = conn.execute("SELECT symbol, market_cap, free_float_pct, last_updated FROM fundamentals").fetchall()
    membership = set(symbols)
    valid = [r for r in rows if r[0] in membership and positive(r[1])]
    return {"market_date": latest, "market_symbols": active, "universe": len(symbols),
            "fundamentals": len(valid), "float_coverage": sum(positive(r[2]) is not None for r in valid),
            "last_fundamentals": max((r[3] for r in valid if r[3]), default=None),
            "coverage_note": "Current NSE NIFTY 500 research universe; BSE-only stocks not included."}


def swing_features(rows):
    """Input is ascending session rows (date, close, volume, delivery_pct)."""
    if len(rows) < 50:
        return None
    closes = [positive(r[1]) for r in rows]
    if any(v is None for v in closes):
        return None
    last = closes[-1]
    sma20, sma50 = mean(closes[-20:]), mean(closes[-50:])
    r5, r20 = (last / closes[-6] - 1) * 100, (last / closes[-21] - 1) * 100
    volumes = [positive(r[2]) for r in rows[-21:]]
    vr = volumes[-1] / mean(volumes[:-1]) if all(v is not None for v in volumes) else None
    deliveries = [finite(r[3]) for r in rows[-21:]]
    dr = None
    if all(v is not None and 0 <= v <= 100 for v in deliveries):
        dr = deliveries[-1] - mean(deliveries[:-1])
    checks = {
        "Positive 5-session return": r5 > 0,
        "Positive 20-session return": r20 > 0,
        "Close above SMA20 above SMA50": last > sma20 > sma50,
        "Volume at least 1.2x prior 20-session average": vr >= 1.2 if vr is not None else None,
        "Delivery percentage above prior 20-session average": dr > 0 if dr is not None else None,
    }
    return {"close": last, "return5": round(r5, 2), "return20": round(r20, 2),
            "sma20": round(sma20, 2), "sma50": round(sma50, 2),
            "volume_ratio": round(vr, 2) if vr is not None else None,
            "delivery_change_pp": round(dr, 2) if dr is not None else None,
            "checks": checks, "score": sum(v is True for v in checks.values()),
            "observed": sum(v is not None for v in checks.values())}


def swing_screen(db=DB, limit=40):
    symbols = universe(db)
    candidates = []
    evaluated = 0
    with closing(ro("myra_technical.db", db)) as conn:
        latest = market_date(conn)
        for symbol in symbols:
            rows = conn.execute(
                "SELECT date, close, volume, delivery_pct FROM technical_data "
                "WHERE symbol=? AND date<=? ORDER BY date DESC LIMIT 65", (symbol, latest)
            ).fetchall()
            if not rows or rows[0][0] != latest:
                continue
            features = swing_features(list(reversed(rows)))
            if features is None:
                continue
            evaluated += 1
            if features["score"] >= 3 and features["observed"] >= 4:
                candidates.append({"symbol": symbol, **features})
    candidates.sort(key=lambda r: (-r["score"], -r["return20"], r["symbol"]))
    return {"as_of": latest, "universe": len(symbols), "evaluated": evaluated,
            "matched": len(candidates), "candidates": candidates[:limit],
            "method": "Five transparent end-of-day momentum checks; >=3 passes and >=4 observed. Not a calibrated prediction."}


def quality_screen(db=DB, limit=40):
    symbols = set(universe(db))
    with closing(ro("myra_valuation.db", db)) as conn:
        conn.row_factory = sqlite3.Row
        records = conn.execute(
            "SELECT symbol, sector, roe, sales_growth, profit_growth, pe, debt_to_equity, "
            "eps, market_cap, last_updated FROM fundamentals"
        ).fetchall()
    candidates = []
    evaluated = 0
    for row in records:
        if row["symbol"] not in symbols or not positive(row["market_cap"]):
            continue
        r = dict(row)
        for key in ("roe", "sales_growth", "profit_growth", "pe", "debt_to_equity", "eps", "market_cap"):
            r[key] = finite(r[key])
        keys = ("roe", "sales_growth", "profit_growth", "pe", "eps")
        observed = sum(r[k] is not None for k in keys)
        score = sum(r[k] is not None and r[k] > 0 for k in keys)
        if observed < 4:
            continue
        evaluated += 1
        if score >= 4 and positive(r["eps"]) and positive(r["pe"]):
            candidates.append({**r, "score": score, "observed": observed})
    candidates.sort(key=lambda r: (-r["score"], r["symbol"]))
    return {"universe": len(symbols), "evaluated": evaluated, "matched": len(candidates),
            "candidates": candidates[:limit],
            "method": "Positive ROE, revenue growth, earnings growth, P/E and EPS checks. No cross-sector valuation ranking; debt is displayed, not scored. Snapshots are not historical financial statements."}


def size_position(entry, stop, capital, risk_pct, fee_pct=0.2, slippage_pct=0):
    values = (entry, stop, capital, risk_pct, fee_pct, slippage_pct)
    if not all(finite(v) is not None for v in values):
        raise ValueError("All sizing inputs must be finite")
    if not 0 < stop < entry or capital <= 0 or not 0 < risk_pct <= 5 or not 0 <= fee_pct <= 5 or not 0 <= slippage_pct <= 2:
        raise ValueError("Require 0 < stop < entry, positive capital, risk 0–5%, fees 0–5% and slippage 0–2% per side")
    fee = fee_pct / 100
    buy = entry * (1 + slippage_pct / 100) * (1 + fee)
    sell = stop * (1 - slippage_pct / 100) * (1 - fee)
    loss_per_share = buy - sell
    qty = min(math.floor(capital / buy),
              math.floor(capital * risk_pct / 100 / loss_per_share))
    return {"shares": qty, "capital_used": round(qty * buy, 2),
            "planned_loss": round(qty * loss_per_share, 2),
            "risk_budget": round(capital * risk_pct / 100, 2), "slippage_pct":slippage_pct, "fee_pct":fee_pct,
            "loss_per_share":round(loss_per_share,4)}


def replay_window(bars, stop_pct, target_pct, fee_pct):
    """Normalize historical open to one unit; stops gap to open, same-bar stop first."""
    entry = bars[0][0]
    stop, target = entry * (1 - stop_pct / 100), entry * (1 + target_pct / 100)
    exit_price, outcome = bars[-1][3], "timeout"
    for opening, high, low, close in bars:
        if opening <= stop:
            exit_price, outcome = opening, "stop"
            break
        if opening >= target:
            exit_price, outcome = target, "target"
            break
        if low <= stop:
            exit_price, outcome = stop, "stop"
            break
        if high >= target:
            exit_price, outcome = target, "target"
            break
    fee = fee_pct / 100
    return outcome, (exit_price * (1 - fee) / (entry * (1 + fee)) - 1) * 100


def historical_replay(symbol, horizon, stop_pct, target_pct, fee_pct, db=DB):
    if horizon not in (5, 10) or not all(finite(v) is not None for v in (stop_pct, target_pct, fee_pct)):
        raise ValueError("Choose 5 or 10 sessions and finite inputs")
    if not 0 < stop_pct < 100 or not 0 < target_pct <= 100 or not 0 <= fee_pct <= 5:
        raise ValueError("Invalid stop, target or fee percentage")
    with closing(ro("myra_technical.db", db)) as conn:
        rows = conn.execute(
            "SELECT date, open, high, low, close FROM technical_data WHERE symbol=? "
            "ORDER BY date DESC LIMIT 1260", (symbol,)
        ).fetchall()
    rows.reverse()
    if len(rows) < horizon * 20:
        raise ValueError("Insufficient history: require at least 20 complete windows")
    counts = {"target": 0, "stop": 0, "timeout": 0}
    returns = []
    # Non-overlapping windows, anchored at the newest complete window.
    for start in range(len(rows) % horizon, len(rows), horizon):
        window = rows[start:start + horizon]
        bars = [tuple(positive(v) for v in row[1:]) for row in window]
        if any(None in b or b[1] < max(b[0], b[3]) or b[2] > min(b[0], b[3]) for b in bars):
            continue
        outcome, result = replay_window(bars, stop_pct, target_pct, fee_pct)
        counts[outcome] += 1
        returns.append(result)
    if len(returns) < 20:
        raise ValueError("Insufficient valid historical windows")
    return {"symbol": symbol, "horizon": horizon, "windows": len(returns),
            "first_date": rows[0][0], "last_date": rows[-1][0], "counts": counts,
            "mean_net_return_pct": round(mean(returns), 2),
            "worst_net_return_pct": round(min(returns), 2),
            "method": "Unconditional non-overlapping historical daily windows; entry at first open, stop first for ambiguous candles, gap stops at open, exit at horizon close. Not setup-conditioned probabilities or an out-of-sample strategy backtest."}
