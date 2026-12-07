"""Mocked cloud calls: no API key, network or real market data."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from contextlib import closing
from myra_app import cloud_research as ai, delivery_market as market

class OrchestrationTests(unittest.TestCase):
    def test_deep_partial_failure_and_budget(self):
        evidence={"ticker":"TEST.NS","technical":{"metrics":{"close":100}},
                  "fundamental":{"snapshot":{}},"news":{},"quantitative":{},"risk":{}}
        def respond(url,**kw):
            self.assertEqual(url,ai.PROVIDERS["groq"])
            self.assertFalse(kw["allow_redirects"])
            prompt=kw["json"]["messages"][0]["content"]
            reply=Mock()
            if "sole specialist role is news." in prompt:
                reply.status_code=429
            else:
                reply.status_code=200
                reply.json.return_value={"choices":[{"message":{"content":"Mock evidence report"}}]}
            return reply
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)
            with patch.object(ai,"configuration",return_value=("groq","mock-model","mock-key")),patch.object(ai,"packets",return_value=evidence),patch("requests.post",side_effect=respond) as post:
                report=ai.generate("TEST.NS",db=db,mode="deep")
                self.assertEqual(post.call_count,6)
                self.assertEqual(report["evidence"],evidence)
                self.assertEqual(report["ticker"],"TEST.NS")
                self.assertEqual(set(report["specialists"]),{"technical","fundamental","quantitative","risk"})
                self.assertIn("news",report["failures"])
                self.assertNotIn("mock-key",str(report))
                with self.assertRaises(ValueError):
                    ai.generate("TEST.NS",db=db,mode="deep")
                self.assertEqual(post.call_count,6)
                ai.generate("TEST.NS",db=db,mode="quick")
                self.assertEqual(post.call_count,7)
            with closing(market.connect(db)) as c:
                self.assertEqual(c.execute("SELECT requests FROM cloud_ai_usage").fetchone()[0],7)
