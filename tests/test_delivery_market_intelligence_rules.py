import unittest
from datetime import date
from myra_app.market_intelligence_rules import relative_return,swing_context,cagr,financial_context

class MarketIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.rows=[(f"{i:03}",100+i,101+i,99+i,100+i,1000000,50) for i in range(65)]
        self.features={"close":164,"atr_pct":2,"return5":3,"return20":14,
            "volume_ratio":1.3,"turnover_cr":10,"checks":{"Close above SMA20 above SMA50":True}}
        self.index={r[0]:100+i*.2 for i,r in enumerate(self.rows)}

    def test_relative_requires_aligned_sessions(self):
        self.assertGreater(relative_return(self.rows,self.index),0)
        self.index.pop("044")
        self.assertIsNone(relative_return(self.rows,self.index))

    def test_stale_and_missing_benchmark_block(self):
        self.assertEqual(swing_context(self.rows,self.features,self.index,"065")["status"],"More market data needed")
        self.assertEqual(swing_context(self.rows,self.features,{},"064")["status"],"More market data needed")

    def test_reference_and_setup(self):
        r=swing_context(self.rows,self.features,self.index,"064",5)
        self.assertEqual(r["status"],"Review swing setup")
        self.assertEqual(r["resistance"],164)
        self.assertLess(r["stop_reference"],r["entry_reference"])
        self.assertGreater(r["target_reference"],r["entry_reference"])

    def test_cagr_and_unknown_cash_flow(self):
        rows=[{"period_end":f"{y}-03-31","Total Revenue":100*1.1**i,"Net Income":10*1.1**i} for i,y in enumerate((2024,2025,2026))]
        self.assertAlmostEqual(cagr(rows,"Total Revenue"),10,places=1)
        self.assertEqual(financial_context({"statements":{"income":rows}},today=date(2026,12,6))["status"],"More research needed")
        self.assertIsNone(cagr(rows[:2],"Total Revenue"))
