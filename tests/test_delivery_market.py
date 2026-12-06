import tempfile
import unittest
from contextlib import closing
from myra_app.delivery_market import connect, nse_records, bse_records, replace_catalog, eligible, replace_prices


class MarketTests(unittest.TestCase):
    def test_catalog_formats(self):
        n = nse_records("SYMBOL, SERIES, ISIN NUMBER, NAME OF COMPANY\nABC,EQ,INE000A01001,Test\n")
        b = bse_records([{"SCRIP_CD":500001,"ISIN_NUMBER":"INE000A01001","STATUS":"Active"}])
        self.assertEqual(n[0][-1],"ABC.NS")
        self.assertEqual(b[0][-1],"500001.BO")

    def test_dedup_and_partial_guard(self):
        with tempfile.TemporaryDirectory() as tmp, closing(connect(tmp)) as c:
            with c:
                c.executemany("INSERT INTO securities VALUES (?,?,?,?,?,1)",[
                    ("NSE","ABC","INE000A01001","ABC","ABC.NS"),
                    ("BSE","500001","INE000A01001","ABC","500001.BO"),
                    ("BSE","500002","INE000A01002","DEF","500002.BO")])
            self.assertEqual([r["ticker"] for r in eligible(c)],["ABC.NS","500002.BO"])
            with self.assertRaises(ValueError):
                replace_catalog(c,"NSE",[])
            self.assertEqual(len(eligible(c)),2)

    def test_short_response_does_not_erase_prices(self):
        with tempfile.TemporaryDirectory() as tmp, closing(connect(tmp)) as c:
            with c:
                c.execute("INSERT INTO prices VALUES ('ABC.NS','2026-12-04',100,101,99,100,1000)")
            with self.assertRaises(ValueError):
                replace_prices(c,"ABC.NS",[])
            self.assertEqual(c.execute("SELECT COUNT(*) FROM prices").fetchone()[0],1)
