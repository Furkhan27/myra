import unittest
from myra_app.opportunity_monitor import advance_experiment
class ProspectiveTests(unittest.TestCase):
    def test_future_only_and_source_guard(self):
        p={"created":"2026-01-01T12:00:00+05:30","source":"test"}
        days=["2026-01-0"+str(i) for i in range(1,7)]
        rows=[(d,100,101,99,100,100000,40) for d in days]
        self.assertIsNone(advance_experiment(p,rows,"changed",days)[0])
        self.assertIsNone(advance_experiment(p,rows,"test",days[:-1])[0])
        self.assertEqual(advance_experiment(p,rows,"test",days)[0]["entry_date"],days[1])
        self.assertIsNone(advance_experiment(p,rows[:-1],"test",days)[0])
