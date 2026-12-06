import unittest
import sqlite3
from myra_app.cloud_research import reserve
class AgentBudgetTests(unittest.TestCase):
    def test_full_batch_reservation(self):
        c=sqlite3.connect(":memory:")
        try:
            reserve(c,6)
            with self.assertRaises(ValueError):reserve(c,6)
            self.assertEqual(c.execute("SELECT requests FROM cloud_ai_usage").fetchone()[0],6)
            for _ in range(4):reserve(c)
            with self.assertRaises(ValueError):reserve(c)
        finally:c.close()
