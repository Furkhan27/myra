import unittest

from myra_app.delivery_research import replay_window, size_position, swing_features


class DeliveryResearchTests(unittest.TestCase):
    def test_cash_cap(self):
        plan = size_position(100, 99.99, 1000, 5, 0)
        self.assertEqual(plan["shares"], 10)
        self.assertLessEqual(plan["capital_used"], 1000)
        with self.assertRaises(ValueError):
            size_position(100, 100, 1000, 1)

    def test_risk_and_fees(self):
        plan = size_position(100, 95, 10000, 1, 0.2)
        self.assertLessEqual(plan["planned_loss"], 100)
        self.assertLessEqual(plan["capital_used"], 10000)

    def test_ambiguous_candle_stop_first(self):
        outcome, result = replay_window([(100, 110, 90, 105)], 5, 8, 0)
        self.assertEqual(outcome, "stop")
        self.assertAlmostEqual(result, -5)

    def test_overnight_gap(self):
        outcome, result = replay_window([(100, 103, 99, 102), (90, 93, 88, 91)], 5, 8, 0)
        self.assertEqual(outcome, "stop")
        self.assertAlmostEqual(result, -10)

    def test_missing_delivery_is_not_a_pass(self):
        rows = [(str(i), 100 + i, 1000, None) for i in range(65)]
        result = swing_features(rows)
        self.assertIsNone(result["checks"]["Delivery percentage above prior 20-session average"])
        self.assertEqual(result["observed"], 4)
        self.assertEqual(result["score"], 3)

    def test_short_history(self):
        self.assertIsNone(swing_features([("2026-12-04", 100, 1000, 50)]))

    def test_sizing_includes_slippage(self):
        p=size_position(100,97,100000,1,.2,.1)
        self.assertEqual(p['shares'],278)
        self.assertLessEqual(p['planned_loss'],1000)
        self.assertLess(p['shares'],size_position(100,97,100000,1,.2)['shares'])
