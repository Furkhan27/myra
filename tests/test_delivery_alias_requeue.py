import tempfile
import unittest
from contextlib import closing
from myra_app import delivery_market as m, delivery_watchlist as w, release1_data as r

class ProviderAliasRequeueTests(unittest.TestCase):
    def test_requeue_once_without_deleting_data(self):
        with tempfile.TemporaryDirectory() as db, closing(m.connect(db)) as c:
            w.init(c)
            r.init(c)
            with c:
                c.execute("INSERT INTO attempts VALUES ('505685.BO','old','bad ticker')")
                c.execute("INSERT INTO attempts VALUES ('TCS.NS','old',NULL)")
                c.execute("INSERT INTO watch_news VALUES ('505685.BO','old','old','[]',NULL)")
                c.execute("INSERT INTO prices VALUES ('505685.BO','2026-12-04',1,1,1,1,100)")
                c.execute("INSERT INTO release1_attempts VALUES ('statements_v2:505685.BO','old','bad ticker')")
            m.requeue_aliases(c)
            self.assertIsNone(c.execute("SELECT 1 FROM attempts WHERE ticker='505685.BO'").fetchone())
            self.assertIsNotNone(c.execute("SELECT 1 FROM attempts WHERE ticker='TCS.NS'").fetchone())
            self.assertEqual(c.execute("SELECT checked,retrieved,headlines FROM watch_news").fetchone()[:],("","old","[]"))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM prices").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM release1_attempts").fetchone()[0],0)
            with c:
                c.execute("INSERT INTO attempts VALUES ('505685.BO','new',NULL)")
            m.requeue_aliases(c)
            self.assertEqual(c.execute("SELECT checked FROM attempts WHERE ticker='505685.BO'").fetchone()[0],"new")
