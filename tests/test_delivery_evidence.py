import unittest
from myra_app.delivery_evidence import safe_news

class EvidenceTests(unittest.TestCase):
    def test_news_requires_public_http_url(self):
        items=[{"content":{"title":"A","canonicalUrl":{"url":"https://example.com/news"},
                           "provider":{"displayName":"Publisher"},"pubDate":"2026-12-04"}},
               {"title":"B","link":"javascript:alert(1)"}]
        out=safe_news(items)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["publisher"],"Publisher")
        self.assertEqual(out[0]["published"],"2026-12-04")
