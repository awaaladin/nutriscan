import logging
from typing import Optional

import requests
from django.conf import settings

from apps.products.medicine_names import GENERIC_MEDICINE_KEYWORDS, is_known_medicine_name

logger = logging.getLogger(__name__)

OFF_API_URL = "https://world.openfoodfacts.org/api/v2/product/{barcode}.json"
# Open Food Facts answers 403 to the default python-requests identity, so say who we are.
OFF_HEADERS = {"User-Agent": "NutriScan/0.4 (nutrition scanner app; https://nutriscan-download.vercel.app)"}


def _classify_product_type(product: dict) -> str:
    off_type = product.get("product_type")  # "food" | "petfood" | "beauty" | "product" | None

    haystack = " ".join(
        product.get("categories_tags", []) + product.get("labels_tags", []),
    ).lower()
    name = product.get("product_name") or ""
    haystack += " " + name.lower()

    if any(keyword in haystack for keyword in GENERIC_MEDICINE_KEYWORDS) or is_known_medicine_name(name):
        return "medicine"
    if off_type and off_type != "food":
        return "non_food"
    return "food"


class OpenFoodFactsClient:
    """Thin client for the Open Food Facts read API.

    Nigerian/local products are frequently missing from Open Food Facts;
    callers should fall back to the community ProductSubmission flow when
    this returns None (see apps.products.views.ScanView).
    """

    def fetch_product(self, barcode: str) -> Optional[dict]:
        try:
            response = requests.get(
                OFF_API_URL.format(barcode=barcode),
                headers=OFF_HEADERS,
                timeout=getattr(settings, "OPEN_FOOD_FACTS_TIMEOUT", 5),
            )
        except requests.RequestException as exc:
            logger.warning("Open Food Facts lookup for %s failed: %s", barcode, exc)
            return None

        if response.status_code != 200:
            # A 404 just means the product isn't listed; anything else (403, 429, 5xx) is a problem on our side.
            if response.status_code != 404:
                logger.warning("Open Food Facts answered %s for %s", response.status_code, barcode)
            return None

        payload = response.json()
        if payload.get("status") != 1:
            return None

        product = payload["product"]
        nutriments = product.get("nutriments", {})

        return {
            "name": product.get("product_name") or "Unknown product",
            "brand": product.get("brands", ""),
            "product_type": _classify_product_type(product),
            "calories_kcal": nutriments.get("energy-kcal_100g"),
            "sugar_g": nutriments.get("sugars_100g"),
            "saturated_fat_g": nutriments.get("saturated-fat_100g"),
            "sodium_mg": _sodium_mg(nutriments),
            "carbohydrates_g": nutriments.get("carbohydrates_100g"),
            "fiber_g": nutriments.get("fiber_100g"),
            "protein_g": nutriments.get("proteins_100g"),
            "ingredients_text": product.get("ingredients_text", ""),
            "additives": product.get("additives_tags", []),
            "image_url": product.get("image_url", ""),
        }


def _sodium_mg(nutriments: dict) -> Optional[float]:
    sodium_g = nutriments.get("sodium_100g")
    if sodium_g is None:
        return None
    return sodium_g * 1000
