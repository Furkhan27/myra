import unittest
import pandas as pd
from myra_app.delivery_evidence import statement_rows,safe_news
from myra_app.delivery_market import provider_ticker
from myra_app.market_intelligence_rules import cagr

class StatementMappingTests(unittest.TestCase):
    def test_raw_and_pretty_names(self):
        for labels in (["TotalRevenue","NetIncome","OperatingIncome"],["Total Revenue","Net Income","Operating Income"]):
            frame=pd.DataFrame([[100,110,121],[10,11,12],[20,22,24]],index=labels,
                columns=pd.to_datetime(["2024-03-31","2025-03-31","2026-03-31"]))
            rows=statement_rows(frame,"income")
            self.assertEqual(rows[0]["Total Revenue"],121)
            self.assertAlmostEqual(cagr(rows,"Total Revenue"),10,places=1)
    def test_empty_and_placeholder(self):
        frame=pd.DataFrame([[None,None]],index=["TotalRevenue"],columns=pd.to_datetime(["2025-03-31","2026-03-31"]))
        self.assertEqual(statement_rows(frame,"income"),[])
    def test_duplicate_title(self):
        items=[{"title":"Same headline","link":"https://example.com/a"},{"title":"Same headline","link":"https://example.com/b"}]
        self.assertEqual(len(safe_news(items)),1)
    def test_vendor_alias(self):
        self.assertEqual(provider_ticker("540693.BO"),"SHISHIND.BO")
        self.assertEqual(provider_ticker("TCS.NS"),"TCS.NS")
        self.assertEqual(provider_ticker("505685.BO"),"TAPARIA.BO")
        self.assertEqual(provider_ticker("531814.BO"),"TIRSARJ.BO")
        self.assertEqual(provider_ticker("543285.BO"),"RCAN.BO")
        self.assertEqual(provider_ticker("543499.BO"),"ACHYUT.BO")
        self.assertEqual(provider_ticker("542046.BO"),"VIVIDM.BO")
