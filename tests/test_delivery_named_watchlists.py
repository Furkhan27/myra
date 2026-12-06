import sqlite3
import unittest
from myra_app import watchlist_store as s


class NamedWatchlistTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE daily_watchlist(ticker TEXT PRIMARY KEY,added TEXT NOT NULL)")
        self.c.execute("INSERT INTO daily_watchlist VALUES ('TCS.NS','old')")
        self.c.commit()
        s.init(self.c)
        self.a=s.save_group(self.c,"Weekly Swing","1")["id"]
        self.b=s.save_group(self.c,"Long term","2")["id"]

    def tearDown(self):
        self.c.close()

    def test_migration_once(self):
        self.assertEqual(s.members(self.c),{"TCS.NS":[s.DEFAULT]})
        s.remove_member(self.c,s.DEFAULT,"TCS.NS")
        s.init(self.c)
        self.assertEqual(s.tickers(self.c),[])
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM daily_watchlist").fetchone()[0],1)

    def test_copy_move_remove_and_deduplicate(self):
        self.assertEqual(s.add_members(self.c,self.a,["TCS.NS","INFY.NS"],"3"),2)
        self.assertEqual(s.add_members(self.c,self.a,["TCS.NS"],"4"),0)
        s.transfer(self.c,self.a,self.b,"TCS.NS",False,"4")
        self.assertEqual(len(s.members(self.c)["TCS.NS"]),3)
        s.transfer(self.c,self.a,self.b,"INFY.NS",True,"4")
        self.assertEqual(s.members(self.c)["INFY.NS"],[self.b])
        s.delete_group(self.c,self.a)
        self.assertEqual(s.tickers(self.c),["INFY.NS","TCS.NS"])
        self.assertEqual(len(s.members(self.c)["TCS.NS"]),2)

    def test_names_and_default(self):
        with self.assertRaises(ValueError):
            s.save_group(self.c," weekly  swing ","3")
        with self.assertRaises(ValueError):
            s.delete_group(self.c,s.DEFAULT)
        s.save_group(self.c,"Groww 1","3",s.DEFAULT)
        self.assertEqual(s.groups(self.c)[0]["name"],"Groww 1")

    def test_unique_limit_and_atomic_transfer(self):
        s.add_members(self.c,self.a,["TCS.NS"],"3",limit=1)
        with self.assertRaises(ValueError):
            s.add_members(self.c,self.a,["INFY.NS"],"3",limit=1)
        with self.assertRaises(ValueError):
            s.transfer(self.c,self.a,"missing","TCS.NS",True,"3")
        self.assertIn(self.a,s.members(self.c)["TCS.NS"])
        self.assertEqual(s.tickers(self.c),["TCS.NS"])
