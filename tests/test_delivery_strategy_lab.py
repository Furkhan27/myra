import unittest
from myra_app.strategy_lab import evidence_status
class StrategyLabTests(unittest.TestCase):
    def test_status_never_promotes(self):
        self.assertEqual(evidence_status({"incomplete":True}),"Incomplete simulation")
        r={"stats":{"trades":40,"mean_net_pct":.2},"net_return_pct":4,"benchmark_return_pct":5}
        self.assertEqual(evidence_status(r),"Below benchmark")
        r["net_return_pct"]=6
        self.assertIn("prospective validation required",evidence_status(r))
        r["stats"]["trades"]=3
        self.assertEqual(evidence_status(r),"Insufficient sample")


    def test_common_window_saved_with_all_strategies(self):
        import tempfile,sqlite3
        from pathlib import Path
        from datetime import date,timedelta
        from contextlib import closing
        from myra_app import strategy_lab as lab,delivery_market as market,release1_data as data
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)
            days=[(date(2025,1,1)+timedelta(days=i)).isoformat() for i in range(200)]
            with closing(sqlite3.connect(db/"myra_metadata.db")) as c,c:
                c.execute("CREATE TABLE index_constituents(index_name TEXT,symbol TEXT)")
                c.executemany("INSERT INTO index_constituents VALUES ('NIFTY 500',?)",[("TEST",),("MISSING",)])
            with closing(sqlite3.connect(db/"myra_technical.db")) as c,c:
                c.execute("CREATE TABLE technical_data(symbol TEXT,date TEXT,open REAL,high REAL,low REAL,close REAL,volume REAL,delivery_pct REAL)")
                c.executemany("INSERT INTO technical_data VALUES (?,?,?,?,?,?,?,?)",[("TEST",d,100+i,101+i,99+i,100+i,1000000,50) for i,d in enumerate(days)])
            with closing(market.connect(db)) as c,c:
                c.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)",[(data.BENCHMARK,d,100+i*.2,101+i*.2,99+i*.2,100+i*.2,1000) for i,d in enumerate(days)])
            result=lab.compare(db=db,max_positions=1)
            self.assertEqual(result["common_coverage"],1)
            self.assertEqual(result["universe"],2)
            self.assertEqual([x["strategy"] for x in result["results"]],list(lab.STRATEGIES))
            self.assertTrue(all(x["risk_basis"]=="prior_equity" for x in result["results"]))
            self.assertEqual(lab.latest(db)["generated"],result["generated"])
