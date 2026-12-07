import unittest
from myra_app.price_integrity import assess,protect
class PriceIntegrityTests(unittest.TestCase):
    def test_same_day_discrepancy_and_stale_quote(self):
        rows=[("2026-12-04",100,101,99,100,1000)]
        a=assess(rows,"2026-12-04",{"date":"2026-12-04","close":50})
        self.assertTrue(a["conflict"])
        self.assertEqual(protect({"matches":[1],"missing":[]},a)["matches"],[])
        self.assertFalse(assess(rows,"2026-12-04",{"date":"2026-12-03","close":50})["conflict"])
