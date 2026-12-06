import unittest
from myra_app.release1_data import parse_filings,parse_ownership

class ReleaseDataTests(unittest.TestCase):
    def test_filings_date_and_link(self):
        r=parse_filings([{"symbol":"TCS","an_dt":"04-Dec-2026 12:00","desc":"Results","attchmntFile":"javascript:bad"}],"announcement")
        self.assertEqual(r[0][2],"2026-12-04")
        self.assertTrue(r[0][-1].startswith("https://www.nseindia.com/"))
        with self.assertRaises(ValueError):
            parse_filings({"error":"blocked"},"announcement")
    def test_ownership_matches_symbol(self):
        row={"symbol":"TCS","date":"30-Sep-2026","pr_and_prgrp":"70","public_val":"30"}
        self.assertEqual(parse_ownership([row],"TCS")[0][2],70)
        with self.assertRaises(ValueError):
            parse_ownership([row],"INFY")
