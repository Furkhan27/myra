"""Opt-in local NSE index and Yahoo fundamentals setup; no brokerage access.

Run from the repository root: python -m myra_app.local_data_sync --help
No market-price rows are modified. Network calls occur only on explicit sync.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "myra_app" / "db"
IST = timezone(timedelta(hours=5, minutes=30))
INDICES = {"NIFTY 50": 50, "NIFTY NEXT 50": 50, "NIFTY 500": 500}
DDL = re.compile(r"^(CREATE (?:TABLE|(?:UNIQUE )?INDEX))\s+", re.I)
SYMBOL = re.compile(r"^[A-Z0-9&_-]+$")


def bootstrap(root=ROOT):
    """Create missing tables/indexes only; never drop or replace databases."""
    root = Path(root)
    db_dir = root / "myra_app" / "db"
    db_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((root / "schema/schema_manifest.json").read_text(encoding="utf-8"))
    for name, info in manifest.items():
        ddl = (root / "schema" / (name + ".sql")).read_text(encoding="utf-8")
        with closing(sqlite3.connect(db_dir / info["file"], timeout=30)) as conn, conn:
            for chunk in ddl.split("\n\n"):
                sql = chunk.strip()
                if not sql or sql.startswith("--"):
                    continue
                if not DDL.match(sql):
                    raise ValueError("Unexpected schema statement: " + sql[:80])
                conn.execute(DDL.sub(r"\1 IF NOT EXISTS ", sql, count=1))
        print("Schema ready:", info["file"])


def parse_index(text, expected):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    headers = {str(k).strip().upper(): k for k in (reader.fieldnames or [])}
    if "SYMBOL" not in headers:
        raise ValueError("Missing Symbol header")
    symbols = sorted({str(row.get(headers["SYMBOL"]) or "").strip().upper()
                      for row in reader} - {""})
    if len(symbols) != expected or not all(SYMBOL.fullmatch(s) for s in symbols):
        raise ValueError(f"Invalid index list: expected {expected}, got {len(symbols)}")
    return symbols


def sync_indices(root=ROOT):
    """Use official configured URLs only; leave existing membership on failure."""
    import requests

    root = Path(root)
    sources = json.loads((root / "config/sources.json").read_text(encoding="utf-8"))["nse_indices"]
    db = root / "myra_app/db/myra_metadata.db"
    failures = []
    with closing(sqlite3.connect(db, timeout=30)) as conn:
        for name, expected in INDICES.items():
            try:
                response = requests.get(sources[name]["primary"],
                                        headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
                response.raise_for_status()
                symbols = parse_index(response.text, expected)
                with conn:
                    conn.execute("DELETE FROM index_constituents WHERE index_name=?", (name,))
                    conn.executemany(
                        "INSERT INTO index_constituents (index_name, symbol) VALUES (?, ?)",
                        [(name, s) for s in symbols],
                    )
                print(f"{name}: {len(symbols)} (official source)")
            except Exception as exc:
                failures.append(name)
                print(f"{name}: FAILED; existing rows retained: {exc}")
        if "NIFTY 500" not in failures:
            with conn:
                conn.execute("""UPDATE symbols_master SET in_nifty500 =
                    (symbol IN (SELECT symbol FROM index_constituents WHERE index_name='NIFTY 500'))""")
    return not failures


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError, OverflowError):
        return None


def snapshot(info):
    """Convert a Yahoo INR quote to canonical fields; absent values stay NULL."""
    cap = number(info.get("marketCap"))
    if info.get("currency") != "INR" or cap is None or cap <= 0:
        raise ValueError("No valid INR market cap")
    shares = number(info.get("sharesOutstanding"))
    floating = number(info.get("floatShares"))
    shares = shares if shares is not None and shares > 0 else None
    ff = 100 * floating / shares if shares and floating and 0 < floating <= shares else None

    def pct(key):
        value = number(info.get(key))
        return value * 100 if value is not None else None

    return {
        "market_cap": cap,
        "shares_outstanding": shares,
        "free_float_pct": ff,
        "sector": info.get("sector") or None,
        "industry": info.get("industry") or None,
        "pe": number(info.get("trailingPE")),
        "eps": number(info.get("trailingEps")),
        "net_margin": number(info.get("profitMargins")),
        "book_value": number(info.get("bookValue")),
        "price_to_book": number(info.get("priceToBook")),
        "roe": pct("returnOnEquity"),
        "sales_growth": pct("revenueGrowth"),
        "profit_growth": pct("earningsGrowth"),
        # Yahoo debtToEquity is in percent; canonical debt/equity is a ratio.
        "debt_to_equity": (number(info.get("debtToEquity")) / 100
                           if number(info.get("debtToEquity")) is not None else None),
    }


def store_snapshot(conn, symbol, data, now):
    """Do not overwrite other providers' rows or invent missing values."""
    existing = conn.execute(
        "SELECT source_nse, source_ms FROM fundamentals WHERE symbol=?", (symbol,)
    ).fetchone()
    if existing and (existing[0] != "YFINANCE" or existing[1]):
        return False
    # Unknown values on a new retrieval remain unknown, rather than making old
    # numbers look like a fresh observation. Only Yahoo-owned rows are refreshed.
    record = {"symbol": symbol, "date": now[:10], **data,
              "source_nse": "YFINANCE", "last_updated": now}
    columns = list(record)
    assignments = ", ".join(f"{c}=excluded.{c}" for c in columns if c != "symbol")
    placeholders = ", ".join("?" for _ in columns)
    with conn:
        conn.execute(
            f"INSERT INTO fundamentals ({', '.join(columns)}) VALUES ({placeholders}) "
            f"ON CONFLICT(symbol) DO UPDATE SET {assignments} "
            "WHERE fundamentals.source_nse='YFINANCE' AND "
            "(fundamentals.source_ms IS NULL OR fundamentals.source_ms='')",
            tuple(record.values()),
        )
    return True


def sync_fundamentals(limit=50, max_age_days=1, delay=1.5, root=ROOT):
    """Fetch only public NIFTY 500 symbols, never portfolio holdings."""
    import os
    import yfinance as yf

    if os.getenv("DISABLE_FUNDAMENTAL_WRITERS", "").strip().lower() == "true":
        raise RuntimeError("Fundamental writers explicitly disabled")
    root = Path(root)
    with closing(sqlite3.connect(root / "myra_app/db/myra_metadata.db")) as meta:
        symbols = [r[0] for r in meta.execute(
            "SELECT symbol FROM index_constituents WHERE index_name='NIFTY 500' ORDER BY symbol"
        )]
    if len(symbols) != 500:
        raise RuntimeError("Run --indices first; verified NIFTY 500 membership required")
    cutoff = (datetime.now(IST) - timedelta(days=max_age_days)).isoformat()
    counts = {"updated": 0, "eligible_float": 0, "skipped": 0, "failed": 0}
    with closing(sqlite3.connect(root / "myra_app/db/myra_valuation.db", timeout=30)) as conn:
        pending = []
        for symbol in symbols:
            if not SYMBOL.fullmatch(symbol):
                counts["skipped"] += 1
                continue
            row = conn.execute(
                "SELECT source_nse, source_ms, last_updated FROM fundamentals WHERE symbol=?",
                (symbol,),
            ).fetchone()
            if row and (row[0] != "YFINANCE" or row[1] or (row[2] or "") >= cutoff):
                counts["skipped"] += 1
                continue
            pending.append(symbol)
        for i, symbol in enumerate(pending[:limit], 1):
            try:
                data = snapshot(yf.Ticker(symbol + ".NS").info)
                if store_snapshot(conn, symbol, data, datetime.now(IST).isoformat()):
                    counts["updated"] += 1
                    counts["eligible_float"] += int(data["free_float_pct"] is not None)
                    print(f"{i}/{min(limit, len(pending))} {symbol}: updated")
            except Exception as exc:
                counts["failed"] += 1
                print(f"{symbol}: {exc}")
                if "rate limit" in str(exc).lower() or "too many requests" in str(exc).lower() or "429" in str(exc):
                    print("Provider rate limit; stopping this batch.")
                    break
            finally:
                time.sleep(delay)
    print(counts)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="create missing schema objects")
    parser.add_argument("--indices", action="store_true", help="refresh official NSE membership")
    parser.add_argument("--fundamentals", action="store_true", help="fetch Yahoo fundamentals")
    parser.add_argument("--limit", type=int, default=50, help="maximum tickers per batch (1-500)")
    parser.add_argument("--watch", action="store_true", help="repeat explicitly selected syncs every 24 hours while running")
    args = parser.parse_args()
    if not (args.init or args.indices or args.fundamentals):
        parser.error("select --init, --indices or --fundamentals")
    if not 1 <= args.limit <= 500:
        parser.error("--limit must be between 1 and 500")
    if args.watch and not (args.indices or args.fundamentals):
        parser.error("--watch requires a sync operation")
    if args.init:
        bootstrap()
    while True:
        ok = True
        if args.indices:
            ok = sync_indices()
        if args.fundamentals and ok:
            result = sync_fundamentals(limit=args.limit)
            ok = result["failed"] == 0
        if not args.watch:
            return 0 if ok else 1
        print("Next sync in 24 hours; Ctrl+C stops the opt-in process.")
        time.sleep(86400)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Sync stopped.")
