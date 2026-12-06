import sqlite3
import unittest
from myra_app import watchlist_store as s

class WatchlistRepairTests(unittest.TestCase):
    def test_repair_preserves_membership_and_skips_unknown(self):
        c=sqlite3.connect(":memory:")
        try:
            s.init(c)
            c.execute("CREATE TABLE securities(ticker TEXT,name TEXT,active INTEGER)")
            c.execute("INSERT INTO securities VALUES ('123456.BO','Example',1)")
            c.commit()
            group=s.save_group(c,"Second","1")["id"]
            s.add_members(c,s.DEFAULT,["OLD.NS","OTHER.NS"],"2")
            s.add_members(c,group,["OLD.NS","123456.BO"],"2")
            s.repair_symbols(c,{"OLD.NS":"123456.BO"},False)
            self.assertIn("OLD.NS",s.tickers(c))
            result=s.repair_symbols(c,{"OLD.NS":"123456.BO","OTHER.NS":"UNKNOWN.NS"},True)
            self.assertEqual(result[0]["status"],"Replaced")
            self.assertEqual(set(s.members(c)["123456.BO"]),{s.DEFAULT,group})
            self.assertEqual(s.tickers(c),["123456.BO","OTHER.NS"])
        finally:
            c.close()
