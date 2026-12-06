import unittest
from myra_web.delivery_guard import permitted, private_network_blocked

class GuardTests(unittest.TestCase):
    def test_proxy_auth_and_origin(self):
        h={"host":"127.0.0.1:3000","x-myra-local-token":"secret"}
        self.assertTrue(permitted(h,"secret"))
        self.assertFalse(permitted(h,"wrong"))
        self.assertFalse(permitted({**h,"origin":"https://evil.example"},"secret"))
        self.assertFalse(permitted({**h,"sec-fetch-site":"cross-site"},"secret"))
        self.assertFalse(permitted({**h,"host":"evil.example"},"secret"))

    def test_portfolio_network_block(self):
        self.assertTrue(private_network_blocked("/api/portfolio/live-prices"))
        self.assertFalse(private_network_blocked("/api/portfolio/holdings"))
