import sqlite3
import unittest
from myra_app.cloud_research import reserve,DAILY_LIMIT
class CloudBudgetTests(unittest.TestCase):
    def test_daily_cap(self):
        c=sqlite3.connect(":memory:")
        try:
            for _ in range(DAILY_LIMIT):reserve(c)
            with self.assertRaises(ValueError):reserve(c)
        finally:c.close()
