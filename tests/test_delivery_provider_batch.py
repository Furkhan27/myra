import unittest
from unittest.mock import patch
from datetime import datetime
from myra_app import provider_batch as batch
from myra_app.cloud_research import reset_seconds
from myra_app.data_gap_details import describe_gaps

class ProviderBatchTests(unittest.TestCase):
    def test_waves_stop_after_rate_limit(self):
        with patch.object(batch,"cooling",return_value=False),patch.object(batch,"cool_down") as cooldown:
            result=list(batch.waves(range(10),lambda x:{"errors":["429"]} if x==1 else {"value":x},width=3))
        self.assertEqual(len(result),3)
        cooldown.assert_called_once()
    def test_gap_details_are_explicit(self):
        result=describe_gaps("2026-12-04","2026-12-04",{}, {},None,{},datetime(2026,12,7))
        self.assertIn("Insufficient history for technical averages",result["price_gaps"])
        self.assertIn("Return on equity unavailable",result["quality_gaps"])
    def test_groq_reset(self):
        self.assertAlmostEqual(reset_seconds("1m2.5s"),62.5)
        self.assertEqual(reset_seconds("15"),15)
        self.assertEqual(reset_seconds(None),0)
