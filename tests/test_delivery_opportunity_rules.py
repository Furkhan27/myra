import unittest
from datetime import date,timedelta
from myra_app.opportunity_rules import evaluate,regime,entry_allowed

def fixture():
    rows=[]
    for i in range(65):
        d=(date(2025,1,1)+timedelta(days=i)).isoformat()
        c=100+i*.15 if i<59 else 108.7+(i-59)*.02
        spread=1.2 if i<60 else .5
        rows.append((d,c,c+spread,c-spread,c,1000000,40))
    return rows,{r[0]:1000+i for i,r in enumerate(rows)}

class OpportunityTests(unittest.TestCase):
    def test_early_candidate_and_no_future_data(self):
        rows,idx=fixture()
        a=evaluate(rows,idx,rows[-1][0])
        self.assertEqual(a["status"],"Early setup to review")
        self.assertIn("prebreakout",[m["strategy"] for m in a["matches"]])
        self.assertEqual(a,evaluate(rows,{**idx,"2099-01-01":100000},rows[-1][0]))
    def test_extended_rally_is_not_selected(self):
        rows,idx=fixture()
        d=rows[-1][0];rows[-1]=(d,125,126,124,125,1000000,40)
        a=evaluate(rows,idx,d)
        self.assertEqual(a["status"],"Extended / avoid chasing")
        self.assertEqual(a["matches"],[])
    def test_missing_calendar_not_a_failed_signal(self):
        rows,idx=fixture();idx.pop(rows[20][0])
        self.assertEqual(evaluate(rows,idx,rows[-1][0])["status"],"Incomplete data")
    def test_zero_volume(self):
        rows,idx=fixture();r=rows[-1];rows[-1]=(*r[:5],0,r[6])
        self.assertEqual(evaluate(rows,idx,r[0])["status"],"Incomplete data")
    def test_future_filing_not_used(self):
        rows,idx=fixture()
        a=evaluate(rows,idx,rows[-1][0],[{"kind":"announcement","date":"2099-01-01","title":"Order award"}])
        self.assertNotIn("catalyst",[m["strategy"] for m in a["matches"]])

    def test_opening_gap_guard(self):
        self.assertTrue(entry_allowed(100,102))
        self.assertFalse(entry_allowed(100,104))
        self.assertFalse(entry_allowed(100,96))
