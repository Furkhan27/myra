import unittest
from datetime import datetime
from myra_app.watchlist_rules import parse_symbols, assess

class WatchlistRulesTests(unittest.TestCase):
    def test_import(self):
        good,bad=parse_symbols("RELIANCE, NSE:TCS\nBSE:500325 RELIANCE.NS foo.bar")
        self.assertEqual(good,["RELIANCE.NS","TCS.NS","500325.BO"])
        self.assertEqual(bad,["FOO.BAR"])
    def test_stale_never_ready(self):
        r=assess({},{},"2026-12-03","2026-12-04",datetime(2026,12,6))
        self.assertEqual(r["swing_status"],"Data needs refresh")
        self.assertEqual(r["long_status"],"More research needed")
    def test_fresh_candidate_and_missing_peer(self):
        t={"checks":{"Close above SMA20 above SMA50":True},"return5":4,"return20":8,
           "volume_ratio":1.3,"turnover_cr":10,"atr_pct":2}
        f={"last_updated":"2026-12-04","roe":20,"sales_growth":12,"profit_growth":10,
           "pe":20,"eps":5,"debt_to_equity":0.2,"sector":"Technology"}
        a=assess(t,f,"2026-12-04","2026-12-04",datetime(2026,12,6),25)
        self.assertEqual(a["swing_status"],"Review swing setup")
        self.assertEqual(a["long_status"],"Review long-term quality")
        self.assertEqual(assess(t,f,"2026-12-04","2026-12-04",datetime(2026,12,6))["long_status"],"More research needed")

    def test_missing_quality_fields_are_unknown(self):
        a=assess(None,{},None,None,datetime(2026,12,7))
        self.assertTrue(all(x['passed'] is None for x in a['quality_checks']))
