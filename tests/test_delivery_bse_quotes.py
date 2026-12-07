import unittest
from myra_app.bse_daily_quotes import parse
class BseQuoteTests(unittest.TestCase):
    def test_catalog_match_and_date(self):
        body="TradDt,FinInstrmId,ISIN,ClsPric,TtlTradgVol\n2026-12-04,505685,INE001A01001,14.03,100\n"
        self.assertEqual(parse(body,"2026-12-04",{"505685":"INE001A01001"},1)[0][3],14.03)
        with self.assertRaises(ValueError):parse(body,"2026-12-03",{"505685":"INE001A01001"},1)
        with self.assertRaises(ValueError):parse(body,"2026-12-04",{"505685":"OTHER"},1)
