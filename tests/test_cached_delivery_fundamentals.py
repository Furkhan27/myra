"""Read cached fundamentals without assuming the Screener.in sidecar is populated."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from myra_web.routes import fundamentals as route


class CachedDeliveryFundamentalsTests(unittest.TestCase):
    def test_yahoo_snapshot_and_float_without_screener(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "myra_valuation.db"
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.execute("""CREATE TABLE fundamentals (
                    symbol TEXT PRIMARY KEY, market_cap REAL, pe REAL, net_margin REAL,
                    free_float_pct REAL, price_to_book REAL, source_nse TEXT, last_updated TEXT
                )""")
                conn.execute("INSERT INTO fundamentals VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             ("TEST", 1000, 10, 0.1, 40, 2.5, "YFINANCE", "2026-12-06"))
                conn.execute("CREATE TABLE screener_fundamentals (symbol TEXT, pbv REAL, roce REAL, last_updated TEXT)")
            with patch.object(route, "DB_DIR", tmp):
                data = route.get_fundamentals("TEST")
            self.assertEqual(data["pbv"], 2.5)
            self.assertEqual(data["pbv_source"], "YFINANCE")
            self.assertEqual(data["free_float_mcap"], 400)
            self.assertEqual(data["last_updated"], "2026-12-06")
            self.assertIsNone(data["promoter_holding_pct"])
            self.assertIsNone(data["roce"])
