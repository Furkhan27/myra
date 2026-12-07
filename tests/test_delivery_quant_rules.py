import unittest
from myra_app import quant_rules as q

class QuantTests(unittest.TestCase):
    def test_stop_first(self):
        rows=[("a",100,110,90,105,1000)]+[("b",100,101,99,100,1000)]*4
        r=q.trade(rows,5,3,6,0,0)
        self.assertEqual(r["reason"],"stop")
        self.assertAlmostEqual(r["net_pct"],-3)
    def test_gap_and_costs(self):
        rows=[("a",100,101,99,100,1000),("b",90,92,88,91,1000)]+[("c",100,101,99,100,1000)]*3
        r=q.trade(rows,5,3,6,.2,.1)
        self.assertEqual(r["reason"],"gap_stop")
        self.assertLess(r["net_pct"],-10)
    def test_no_invented_missing_bars(self):
        self.assertIsNone(q.trade([None]*5,5,3,6,.2,.1))
        self.assertIsNone(q.bootstrap([]))
    def test_validation(self):
        with self.assertRaises(ValueError):q.validate(5,0,6,.2,.1)
        with self.assertRaises(ValueError):q.validate(5,float("nan"),6,.2,.1)

    def test_missing_after_known_exit_not_a_filter(self):
        r=q.trade([('a',100,110,90,100,1000),None,None,None,None],5,3,6,0,0)
        self.assertEqual(r['reason'],'stop')
        self.assertIsNone(q.trade([('a',100,101,99,100,1000),None,None,None,None],5,3,6,0,0))
