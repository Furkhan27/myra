import unittest
from unittest.mock import patch
from myra_app.quant_engine import walk_windows

class WalkForwardTests(unittest.TestCase):
    def test_selection_uses_only_earlier_data(self):
        days=[f"{i:04}" for i in range(441)]
        calls=[]
        def sample(rows,idx,days,start,end,horizon,stop,target,fee,slippage):
            calls.append((start,end,horizon,stop))
            return [{"net_pct":2 if stop==3 else 1,"reason":"target"}]*12,0
        with patch("myra_app.quant_engine.sample",side_effect=sample):
            result=walk_windows([],{},days,"fixture",.2,.1)
        self.assertEqual(len(result["folds"]),3)
        self.assertEqual(result["folds"][0]["test_from"],"0252")
        self.assertEqual(calls[:4],[(0,252,5,3),(0,252,5,4),(0,252,10,3),(0,252,10,4)])
        self.assertEqual(calls[4],(252,315,5,3))
        self.assertEqual(result["aggregate"]["trades"],36)

    def test_no_training_evidence(self):
        with patch("myra_app.quant_engine.sample",return_value=([],0)):
            result=walk_windows([],{},[f"{i:04}" for i in range(378)],"fixture",.2,.1)
        self.assertEqual(result["aggregate"]["trades"],0)
        self.assertEqual(result["folds"][0]["status"],"Insufficient training trades")
