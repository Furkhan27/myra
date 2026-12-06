"""Offline tests for the optional local data bootstrap service."""
import sqlite3
import unittest

from myra_app.local_data_sync import parse_index, snapshot, store_snapshot


class LocalDataSyncTests(unittest.TestCase):
    def test_index_validation(self):
        self.assertEqual(parse_index("Symbol,Name\nABC,A\nXYZ,B\n", 2), ["ABC", "XYZ"])
        with self.assertRaises(ValueError):
            parse_index("Symbol\nABC\nABC\n", 2)

    def test_snapshot_units_and_missing(self):
        data = snapshot({"currency": "INR", "marketCap": 1e9,
                         "sharesOutstanding": 100, "floatShares": 25,
                         "returnOnEquity": 0.15, "debtToEquity": 50})
        self.assertEqual(data["free_float_pct"], 25)
        self.assertEqual(data["roe"], 15)
        self.assertEqual(data["debt_to_equity"], 0.5)
        self.assertIsNone(data["pe"])
        self.assertIsNone(snapshot({"currency": "INR", "marketCap": 1,
                                    "sharesOutstanding": 100, "floatShares": 101})["free_float_pct"])
        with self.assertRaises(ValueError):
            snapshot({"currency": "USD", "marketCap": 1e9})

    def test_write_guard(self):
        conn = sqlite3.connect(":memory:")
        try:
            data = snapshot({"currency": "INR", "marketCap": 1e9})
            cols = ", ".join(k + " REAL" for k in data)
            conn.execute("CREATE TABLE fundamentals (symbol TEXT PRIMARY KEY, date TEXT, "
                         "source_nse TEXT, source_ms TEXT, last_updated TEXT, " + cols + ")")
            self.assertTrue(store_snapshot(conn, "ABC", data, "2026-12-06T00:00:00+05:30"))
            self.assertEqual(conn.execute("SELECT market_cap FROM fundamentals").fetchone()[0], 1e9)
            conn.execute("UPDATE fundamentals SET source_ms='OTHER'")
            self.assertFalse(store_snapshot(conn, "ABC", data, "2026-12-07T00:00:00+05:30"))
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
