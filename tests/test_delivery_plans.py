import unittest

from myra_app.delivery_plans import plan_levels, close_status


class PlanTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(plan_levels(100, 95, 110, 5), 2.0)
        with self.assertRaises(ValueError):
            plan_levels(100, 101, 110, 5)

    def test_close_monitor(self):
        self.assertEqual(close_status(111, 100, 95, 110, 3, 5, True), "Above target reference")
        self.assertEqual(close_status(94, 100, 95, 110, 3, 5, True), "Below stop reference")
        self.assertEqual(close_status(111, 100, 95, 110, 3, 5, False), "Price needs refresh")
