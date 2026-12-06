import unittest
from myra_app.delivery_portfolio import value_holdings, holding_ticker

class PortfolioTests(unittest.TestCase):
    def test_missing_quote_is_not_zero(self):
        h=[{"symbol":"ABC","net_qty":10,"avg_price":100},
           {"symbol":"DEF","net_qty":5,"avg_price":100}]
        p=value_holdings(h,{"ABC.NS":{"close":110,"date":"2026-12-04"}})
        self.assertEqual(p["priced"],1)
        self.assertIsNone(p["total_value"])
        self.assertIsNone(p["holdings"][1]["pnl"])
        self.assertEqual(p["covered_value"],1100)

    def test_complete_quote(self):
        p=value_holdings([{"symbol":"ABC","net_qty":10,"avg_price":100}],
                         {"ABC.NS":{"close":110}})
        self.assertEqual(p["total_pnl"],100)
        self.assertEqual(p["top3_weight_pct"],100)
        self.assertEqual(holding_ticker({"symbol":"500325","category":"BSE EQ"}),"500325.BO")
