from unittest.mock import patch

import requests
from django.test import SimpleTestCase

from .open_food_facts import OFF_HEADERS, OpenFoodFactsClient

GET = "apps.integrations.open_food_facts.requests.get"


class FakeResponse:
    def __init__(self, status_code=200, body=None):
        self.status_code = status_code
        self._body = body or {}

    def json(self):
        return self._body


class OpenFoodFactsClientTests(SimpleTestCase):
    def test_identifies_itself(self):
        # Open Food Facts rejects the default python-requests identity with a 403.
        with patch(GET, return_value=FakeResponse(404)) as get:
            OpenFoodFactsClient().fetch_product("3017620422003")
        sent = get.call_args.kwargs["headers"]
        self.assertEqual(sent, OFF_HEADERS)
        self.assertNotIn("python-requests", sent["User-Agent"])
        self.assertTrue(sent["User-Agent"].startswith("NutriScan/"))

    def test_found_product(self):
        body = {"status": 1, "product": {"product_name": "Nutella", "brands": "Ferrero", "nutriments": {"sugars_100g": 56.3}}}
        with patch(GET, return_value=FakeResponse(200, body)):
            product = OpenFoodFactsClient().fetch_product("3017620422003")
        self.assertEqual(product["name"], "Nutella")
        self.assertEqual(product["sugar_g"], 56.3)

    def test_blocked_request_is_logged_not_silent(self):
        with patch(GET, return_value=FakeResponse(403)):
            with self.assertLogs("apps.integrations.open_food_facts", level="WARNING") as logs:
                self.assertIsNone(OpenFoodFactsClient().fetch_product("3017620422003"))
        self.assertIn("403", logs.output[0])

    def test_unlisted_product_is_quiet(self):
        with patch(GET, return_value=FakeResponse(404)):
            with self.assertNoLogs("apps.integrations.open_food_facts", level="WARNING"):
                self.assertIsNone(OpenFoodFactsClient().fetch_product("0000000000000"))

    def test_network_failure_returns_none(self):
        with patch(GET, side_effect=requests.ConnectionError("down")):
            with self.assertLogs("apps.integrations.open_food_facts", level="WARNING"):
                self.assertIsNone(OpenFoodFactsClient().fetch_product("3017620422003"))
