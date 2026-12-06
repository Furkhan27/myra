import unittest
from myra_app.vantage_charts import candle
from myra_app.vantage_progress import track,report,status

class ChartProgressTests(unittest.TestCase):
    def test_ohlc(self):
        self.assertEqual(candle("2026-12-04",[100,105,99,103,0])["close"],103)
        self.assertIsNone(candle("2026-12-04",[100,98,90,99,1]))
        self.assertIsNone(candle("2026-12-04",[None,105,99,103,1]))
    def test_monotonic_progress_and_failure(self):
        ident="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        with track(ident,"test"):
            report(40,"step")
            report(20,"second")
            self.assertEqual(status(ident)["percent"],40)
            report(100,"finishing")
            self.assertEqual(status(ident)["percent"],99)
        self.assertEqual(status(ident)["percent"],100)
        with self.assertRaises(ValueError):
            with track(ident,"test"):
                raise ValueError("test")
        self.assertEqual(status(ident)["state"],"failed")
