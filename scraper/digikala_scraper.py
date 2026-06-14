"""
Digikala product scraper.

Fetches product name, price, availability, and product ID from a Digikala
product URL by parsing the page HTML.

NOTE ON HTML STRUCTURE (as of mid-2024):
  • Product title  : <h1> inside a <div> with data-testid="product-title-container">
                     (fallback: first <h1> on the page)
  • Price          : Digikala embeds a JSON blob in a <script id="__NEXT_DATA__"> tag
                     when SSR is active. The scraper tries that first, then falls back
                     to a CSS-class selector on the rendered HTML.
  • Availability   : derived from price presence and the JSON `status` field.
  • Product ID     : extracted from the URL pattern /product/dkp-<id>/

If Digikala changes its page structure these selectors will need updating – see
the inline comments for guidance.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from scraper.config import DEFAULT_HEADERS, REQUEST_TIMEOUT, DEFAULT_CURRENCY


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_product_id(url: str) -> str | None:
    """Pull the DKP product ID from a Digikala URL."""
    match = re.search(r"/product/(dkp-\d+)", url, re.IGNORECASE)
    return match.group(1) if match else None


def _price_from_next_data(soup: BeautifulSoup) -> tuple[int | None, bool]:
    """
    Try to read price & availability from the embedded Next.js JSON payload.

    Returns (price_in_IRR, is_available).
    Price is already in Rials (Digikala stores Tomans × 10 in the JSON sometimes;
    the actual field key is `default_variant.price.rrp_price` or similar – we
    probe several candidates).
    """
    script_tag = soup.find("script", {"id": "__NEXT_DATA__"})
    if not script_tag or not script_tag.string:
        return None, False

    try:
        data: dict[str, Any] = json.loads(script_tag.string)
    except json.JSONDecodeError:
        return None, False

    # Walk the nested structure. Digikala's Next.js payload nests product data
    # under props > pageProps > data > product.
    try:
        product = (
            data.get("props", {})
            .get("pageProps", {})
            .get("data", {})
            .get("product", {})
        )
    except AttributeError:
        return None, False

    if not product:
        return None, False

    # Status can be "confirmed" (in stock) or other values (out of stock, etc.)
    status: str = product.get("status", "")
    is_available = status.lower() == "confirmed"

    # Price candidates (Digikala uses Toman in the UI; JSON may use Rial or Toman)
    default_variant: dict = product.get("default_variant", {}) or {}
    price_obj: dict = default_variant.get("price", {}) or {}

    # Try multiple price keys; multiply Toman by 10 to get Rial if needed.
    for key in ("rrp_price", "selling_price", "original_price"):
        raw = price_obj.get(key)
        if raw:
            try:
                price_int = int(raw)
                # Digikala JSON stores prices in Toman (1 Toman = 10 Rial).
                # Convert to Rial for consistency with DEFAULT_CURRENCY = "IRR".
                return price_int * 10, is_available
            except (TypeError, ValueError):
                continue

    return None, is_available


def _price_from_html(soup: BeautifulSoup) -> int | None:
    """
    Fallback: scrape price from rendered HTML elements.

    Digikala injects prices into spans that carry Persian digit text.
    The selector targets the most prominent price display on the PDP.
    Update the selector string if Digikala changes its CSS class names.
    """
    # CSS selector (as of 2024-05): data-testid attribute is more stable than
    # class names across deployments.
    candidates = [
        soup.find(attrs={"data-testid": "price-final"}),
        soup.find(attrs={"data-testid": "pdp-price-final"}),
        # Generic fallback – the largest numeric span visible on PDPs.
        soup.select_one('span[class*="price"]'),
    ]

    for tag in candidates:
        if tag is None:
            continue
        raw_text = tag.get_text(strip=True)
        # Remove Persian comma separators and non-digit characters.
        digits_only = re.sub(r"[^\d]", "", raw_text)
        if digits_only:
            return int(digits_only) * 10  # Toman → Rial

    return None


def _title_from_html(soup: BeautifulSoup) -> str:
    """Extract the product title. Tries structured selectors before h1 fallback."""
    # 1. data-testid attribute (most stable across redesigns)
    tag = soup.find(attrs={"data-testid": "product-title"})
    if tag:
        return tag.get_text(strip=True)

    # 2. Structured h1 inside the title container
    container = soup.find(attrs={"data-testid": "product-title-container"})
    if container:
        h1 = container.find("h1")
        if h1:
            return h1.get_text(strip=True)

    # 3. First h1 on the page
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)

    return "Unknown Product"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_product_info(url: str, session: requests.Session | None = None) -> dict[str, Any]:
    """
    Fetch product information from a Digikala product page.

    Args:
        url: Full Digikala product URL, e.g.
             ``https://www.digikala.com/product/dkp-XXXXXXX/``
        session: Optional :class:`requests.Session` to reuse TCP connections
                 and honour any cookies already set.

    Returns:
        A dictionary with the following keys:

        .. code-block:: python

            {
                "source":       "digikala",
                "url":          str,
                "product_id":   str | None,   # e.g. "dkp-12345678"
                "title":        str,
                "price":        int | None,   # in IRR (Rial)
                "currency":     str,           # "IRR"
                "in_stock":     bool,
                "error":        str | None,   # populated on failure
            }
    """
    result: dict[str, Any] = {
        "source": "digikala",
        "url": url,
        "product_id": _extract_product_id(url),
        "title": "Unknown Product",
        "price": None,
        "currency": DEFAULT_CURRENCY,
        "in_stock": False,
        "error": None,
    }

    _session = session or requests.Session()

    try:
        response = _session.get(
            url,
            headers=DEFAULT_HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
        response.raise_for_status()
    except requests.exceptions.Timeout:
        result["error"] = f"Request timed out after {REQUEST_TIMEOUT}s"
        return result
    except requests.exceptions.HTTPError as exc:
        result["error"] = f"HTTP error: {exc.response.status_code}"
        return result
    except requests.exceptions.RequestException as exc:
        result["error"] = f"Network error: {exc}"
        return result

    soup = BeautifulSoup(response.text, "html.parser")

    # Title
    result["title"] = _title_from_html(soup)

    # Price + availability – prefer the JSON payload (more reliable)
    price, in_stock = _price_from_next_data(soup)
    if price is None:
        price = _price_from_html(soup)
        in_stock = price is not None  # If we found a price assume it's available

    result["price"] = price
    result["in_stock"] = in_stock

    return result
