"""Regression checks for the Multibagger Pro route's UI contract."""
import unittest
from fastapi import HTTPException
from myra_web.routes.scanners import _multibagger_parse, _multibagger_build


class MultibaggerRouteTests(unittest.TestCase):
    def test_quick_window_uses_accumulation_base_scanner(self):
        kwargs, date = _multibagger_parse({"base_days": 21, "min_dar": 0.2})
        scanner = _multibagger_build(kwargs, date)
        self.assertEqual(type(scanner).__name__, "AccumulationBaseScanner")
        self.assertEqual(scanner.base_days, 21)
        self.assertEqual(scanner.min_dar, 0.2)

    def test_historical_request_is_not_silently_treated_as_live(self):
        with self.assertRaises(HTTPException):
            _multibagger_parse({"scan_date": "2025-01-01"})

    def test_invalid_inputs_rejected(self):
        for payload in ({"base_days": 1}, {"min_dar": "nan"},
                        {"min_mcap": 1000, "max_mcap": 100},
                        {"target_dar": 0}):
            with self.subTest(payload=payload), self.assertRaises(HTTPException):
                _multibagger_parse(payload)
