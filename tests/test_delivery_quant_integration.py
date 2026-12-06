"""Synthetic market dates and prices, never live requests."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
from contextlib import closing
from myra_app import delivery_market as market,release1_data as data,quant_engine as quant

class QuantIntegration(unittest.TestCase):
    def test_single_and_portfolio_holdout(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)
            days=[(date(2025,1,1)+timedelta(days=i)).isoformat() for i in range(200)]
            with closing(sqlite3.connect(db/"myra_metadata.db")) as c,c:
                c.execute("CREATE TABLE index_constituents(index_name TEXT,symbol TEXT)")
                c.execute("INSERT INTO index_constituents VALUES ('NIFTY 500','TEST')")
            with closing(sqlite3.connect(db/"myra_technical.db")) as c,c:
                c.execute("CREATE TABLE technical_data(symbol TEXT,date TEXT,open REAL,high REAL,low REAL,close REAL,volume REAL,delivery_pct REAL)")
                c.executemany("INSERT INTO technical_data VALUES (?,?,?,?,?,?,?,?)",
                    [("TEST",d,100+i,101+i,99+i,100+i,1000000,50) for i,d in enumerate(days)])
            with closing(market.connect(db)) as c,c:
                c.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)",
                    [(data.BENCHMARK,d,100+i*.2,101+i*.2,99+i*.2,100+i*.2,1000) for i,d in enumerate(days)])
            r=quant.replay("TEST.NS",db=db)
            self.assertEqual(r["split_date"],days[140])
            self.assertGreater(r["holdout"]["trades"],0)
            self.assertTrue(all(t["signal_date"]>=days[140] and t["entry_date"]>t["signal_date"] for t in r["recent_trades"]))
            p=quant.portfolio(db=db,max_positions=1)
            self.assertFalse(p.get("incomplete",False))
            self.assertGreater(p["stats"]["trades"],0)
            self.assertEqual(p["end"],days[-1])
            self.assertGreater(p["final_equity"],0)
            self.assertGreaterEqual(p["max_drawdown_pct"],0)
