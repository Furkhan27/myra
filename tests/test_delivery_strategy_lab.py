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
