import unittest
from myra_app.paper_delivery import advance,balance
class PaperTests(unittest.TestCase):
    def order(self):
        return dict(status="pending",after_date="2026-12-06",allocation=10000,horizon=5,stop_pct=3,target_pct=6,fee=0,slippage=0)
    def test_no_backdating_and_gap(self):
        rows={"2026-12-04":("2026-12-04",100,110,90,100,1000),
              "2026-12-07":("2026-12-07",100,101,99,100,1000),
              "2026-12-08":("2026-12-08",90,91,89,90,1000)}
        r=advance(self.order(),rows,"test",sorted(rows))
        self.assertEqual(r["entry_date"],"2026-12-07")
        self.assertEqual(r["reason"],"gap_stop")
        self.assertEqual(r["proceeds"],9000)
    def test_missing_entry(self):
        r=advance(self.order(),{},"test",["2026-12-07"])
        self.assertEqual(r["status"],"pending")
    def test_reserved_cash(self):
        self.assertEqual(balance([{"status":"pending","allocation":10000}]),(100000,10000))
