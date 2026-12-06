"""Synthetic local SQLite integration — no provider calls or private data."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from unittest.mock import patch

from myra_app import delivery_market as market
from myra_app import delivery_watchlist as watch
from myra_app import release1_engine as engine
from myra_app import release1_data as data
from myra_app.delivery_evidence import init as evidence_init


class ReleaseOneIntegration(unittest.TestCase):
    def test_watchlist_and_discover_share_freshness_and_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)
            end=date(2026,12,4)
            dates=[(end-timedelta(days=64-i)).isoformat() for i in range(65)]
            with closing(sqlite3.connect(db/"myra_metadata.db")) as c,c:
                c.execute("CREATE TABLE index_constituents(index_name TEXT,symbol TEXT)")
                c.execute("INSERT INTO index_constituents VALUES ('NIFTY 500','TEST')")
            with closing(sqlite3.connect(db/"myra_technical.db")) as c,c:
                c.execute("CREATE TABLE technical_data(symbol TEXT,date TEXT,open REAL,high REAL,low REAL,close REAL,volume REAL,delivery_pct REAL)")
                c.executemany("INSERT INTO technical_data VALUES (?,?,?,?,?,?,?,?)",
                    [("TEST",d,100+i,101+i,99+i,100+i,1000000,50) for i,d in enumerate(dates)])
            with closing(sqlite3.connect(db/"myra_valuation.db")) as c,c:
                c.execute("CREATE TABLE fundamentals(symbol TEXT,sector TEXT,pe REAL,last_updated TEXT)")
            with closing(market.connect(db)) as c:
                data.init(c)
                evidence_init(c)
                with c:
                    c.execute("INSERT INTO securities VALUES ('NSE','TEST','INE000A01001','Test company','TEST.NS',1)")
                    c.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)",
                        [(data.BENCHMARK,d,100+i*.2,101+i*.2,99+i*.2,100+i*.2,1000) for i,d in enumerate(dates)])
            watch.add("TEST",db)
            with patch.object(watch,"expected_session",return_value=end.isoformat()):
                result=watch.dashboard(db)
                self.assertEqual(result["rows"][0]["identity"]["status"],"Exchange catalog match")
                self.assertEqual(result["rows"][0]["swing_status"],"Review swing setup")
                screen=engine.swing_screen(db)
                self.assertEqual([r["ticker"] for r in screen["candidates"]],["TEST.NS"])
            with patch.object(watch,"expected_session",return_value="2026-12-07"):
                self.assertEqual(watch.dashboard(db)["rows"][0]["swing_status"],"More market data needed")
                self.assertEqual(engine.swing_screen(db)["matched"],0)
