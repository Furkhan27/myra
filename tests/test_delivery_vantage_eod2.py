import unittest,tempfile
from pathlib import Path
from myra_app.vantage_eod2 import parse_csv
class Eod2RevisionTests(unittest.TestCase):
    def test_whole_series_and_bad_candle(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"TEST.csv"
            p.write_text("Date,Open,High,Low,Close,Volume,DLV_QTY\n2025-01-01,100,101,99,100,1000,400\n2025-01-02,0,101,99,100,1000,400\n2025-01-03,101,102,100,101,1000,600\n")
            rows=parse_csv(p)
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[-1][-1],60)
            self.assertEqual(len(parse_csv(p,1)),1)
            p.write_text("Date,Open,High,Low,Close,Volume\n2025-01-02,100,101,99,100,1000\n2025-01-01,100,101,99,100,1000\n")
            with self.assertRaises(ValueError):parse_csv(p)
