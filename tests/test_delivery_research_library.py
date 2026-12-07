import tempfile,unittest
from pathlib import Path
from myra_app.research_library import save_note,save_report,read,delete_report
class JournalTests(unittest.TestCase):
    def test_persistence_isolation_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)
            save_note("TEST.NS","Private thesis",db)
            result={"ticker":"TEST.NS","generated_at":"2026-12-07T12:00:00+05:30","analysis":"Public report"}
            save_report(result,db)
            self.assertEqual(read("TEST.NS",db)["note"],"Private thesis")
            self.assertEqual(read("TEST.NS",db)["reports"][0]["report"],result)
            self.assertEqual(read("OTHER.NS",db)["reports"],[])
            delete_report("TEST.NS",result["generated_at"],db)
            self.assertEqual(read("TEST.NS",db)["reports"],[])
            self.assertEqual(read("TEST.NS",db)["note"],"Private thesis")
