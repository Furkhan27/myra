import unittest
from myra_app.delivery_intelligence import metrics, swing_eligible

class IntelligenceTests(unittest.TestCase):
    def test_missing_turnover_blocks(self):
        rows=[(str(i),100+i,101+i,99+i,100+i,None,None) for i in range(65)]
        self.assertFalse(swing_eligible(metrics(rows)))

    def test_cash_momentum_rules(self):
        rows=[(str(i),100+i,101+i,99+i,100+i,1000000,50) for i in range(65)]
        self.assertTrue(swing_eligible(metrics(rows)))
