import unittest
from myra_app.paper_delivery import advance
class ManualExitTests(unittest.TestCase):
    def test_future_open_only(self):
        p=dict(status="pending",after_date="2026-12-06",allocation=10000,horizon=5,stop_pct=3,target_pct=6,fee=0,slippage=0,exit_requested="2026-12-07")
        rows={"2026-12-07":("2026-12-07",100,101,99,100,1000),
              "2026-12-08":("2026-12-08",102,103,101,103,1000)}
        r=advance(p,rows,"test",sorted(rows))
        self.assertEqual(r["exit_date"],"2026-12-08")
        self.assertEqual(r["reason"],"manual_exit")
        self.assertEqual(r["proceeds"],10200)
