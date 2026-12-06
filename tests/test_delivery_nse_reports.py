import unittest
from datetime import date
from myra_app.delivery_nse_reports import parse_report

HEADER="SYMBOL,SERIES,DATE1,CLOSE_PRICE,TTL_TRD_QNTY,DELIV_QTY,DELIV_PER\n"
class NSEReportTests(unittest.TestCase):
    def test_exact_date_and_ratio(self):
        rows=parse_report(HEADER+"ABC,EQ,04-Dec-2026,100,1000,500,50\n",date(2026,12,4),1)
        self.assertEqual(rows[0][-1],50)
        with self.assertRaises(ValueError):
            parse_report(HEADER+"ABC,EQ,03-Dec-2026,100,1000,500,50\n",date(2026,12,4),1)
    def test_missing_ratio_remains_unknown(self):
        rows=parse_report(HEADER+"ABC,EQ,04-Dec-2026,100,1000,-,-\n",date(2026,12,4),1)
        self.assertIsNone(rows[0][-1])
