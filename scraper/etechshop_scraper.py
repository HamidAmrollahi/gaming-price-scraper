"""
eTechShop product scraper.

Fetches product name, price, availability, and product ID from an eTechShop
product URL (etechshop.ir) by parsing the page HTML.

NOTE ON HTML STRUCTURE (as of mid-2024):
  • eTechShop runs on a standard WooCommerce / custom PHP stack.
  • Product title  : <h1 class="product_title"> or first <h1>
  • Price          : <span class="price"> → inner <span class="woocommerce-Price-amount">
                     or <bdi> containing the numeric value
  • Availability   : <p class="stock in-stock"> or <p class="stock out-of-stock">
  • Product ID     : URL slug (no numeric ID exposed in most URLs); we use the
                     URL path as the identifier, or look for a hidden input
                     named "product_id" / data attribute.

If eTechShop changes its page structure update the selectors below.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from scraper.config import DEFAULT_HEADERS, REQUEST_TIMEOUT, DEFAULT_CURRENCY


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_product_id(url: str) -> str | None:
    """
    Derive a stable product identifier from the URL path.

    eTechShop URLs look like:
        https://etechshop.ir/product/rtx-4070-super/
    We return the last meaningful path segment as the ID.
    """
    path = urlparse(url).path.rstrip("/")
    slug = path.rsplit("/", 1)[-1]
    return slug if slug else None


def _persian_price_to_int(text: str) -> int | None:
    """
    Convert a price string (may contain Persian/Arabic digits and comma/dot
    separators) to an integer Toman value, then return as Rial (× 10).
    """
    # Map Eastern Arabic / Urdu digits → ASCII
    _DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    normalised = text.translate(_DIGIT_MAP)
    # Strip everything that is not a digit
    digits_only = re.sub(r"[^\d]", "", normalised)
    if not digits_only:
        return None
    toman = int(digits_only)
    return toman * 10  # Toman → Rial (IRR)


def _price_from_html(soup: BeautifulSoup) -> int | None:
    """
    Extract the current selling price from an eTechShop product page.

    Strategy:
    1. WooCommerce standard: ``<p class="price"> … <span class="woocommerce-Price-amount"> … <bdi>``
    2. Fallback: any ``<span>`` or ``<bdi>`` whose text is purely numeric after
       stripping separators.
    """
    # --- Strategy 1: WooCommerce price block ---
    price_container = soup.select_one("p.price, div.price, span.price")
    if price_container:
        # Inside WooCommerce the *current* (discounted) price lives in the last
        # <ins> tag when on sale; otherwise directly in the amount span.
        ins = price_container.select_one("ins .woocommerce-Price-amount bdi")
        if ins:
            return _persian_price_to_int(ins.get_text())

        amount = price_container.select_one(".woocommerce-Price-amount bdi")
        if amount:
            return _persian_price_to_int(amount.get_text())

        # Some themes wrap the amount directly
        amount2 = price_container.select_one(".woocommerce-Price-amount")
        if amount2:
            return _persian_price_to_int(amount2.get_text())

    # --- Strategy 2: generic numeric span / bdi ---
    for tag in soup.select("span, bdi"):
        text = tag.get_text(strip=True)
        # A valid price looks like "۱۲,۵۰۰,۰۰۰" – at least 4 digits after strip
        normalised = re.sub(r"[^\d۰-۹٠-٩]", "", text)
        _DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        ascii_digits = normalised.translate(_DIGIT_MAP)
        if len(ascii_digits) >= 4:
            toman = int(ascii_digits)
            # Sanity check: a realistic Iranian price is between 10,000 and
            # 10,000,000,000 Toman (10 thousand to 10 billion).
            if 10_000 <= toman <= 10_000_000_000:
                return toman * 10

    return None


def _availability_from_html(soup: BeautifulSoup) -> bool:
    """
    Determine stock status from WooCommerce availability elements.

    Returns True if the product is listed as in-stock.
    """
    stock_tag = soup.select_one("p.stock")
    if stock_tag:
        classes = stock_tag.get("class", [])
        if "in-stock" in classes:
            return True
        if "out-of-stock" in classes:
            return False

    # Fallback: look for text cues in Persian
    page_text = soup.get_text()
    if "ناموجود" in page_text or "اتمام موجودی" in page_text:
        return False
    if "موجود" in page_text:
        return True

    return False  # Unknown → assume unavailable


def _title_from_html(soup: BeautifulSoup) -> str:
    """Extract the product title from an eTechShop product page."""
    # WooCommerce standard title element
    h1 = soup.select_one("h1.product_title") or soup.find("h1")
    if h1:
        return h1.get_text(strip=True)
    # Meta title as last resort
    meta = soup.find("meta", {"property": "og:title"})
    if meta and meta.get("content"):
        return meta["content"].strip()
    return "Unknown Product"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_product_info(url: str, session: requests.Session | None = None) -> dict[str, Any]:
    """
    Fetch product information from an eTechShop product page.

    Args:
        url: Full eTechShop product URL, e.g.
             ``https://etechshop.ir/product/rtx-4070-super/``
        session: Optional :class:`requests.Session` for connection reuse.

    Returns:
        A dictionary with the following keys:

        .. code-block:: python

            {
                "source":       "etechshop",
                "url":          str,
                "product_id":   str | None,   # URL slug
                "title":        str,
                "price":        int | None,   # in IRR (Rial)
                "currency":     str,           # "IRR"
                "in_stock":     bool,
                "error":        str | None,
            }
    """
    result: dict[str, Any] = {
        "source": "etechshop",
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

    result["title"] = _title_from_html(soup)
    result["price"] = _price_from_html(soup)
    result["in_stock"] = _availability_from_html(soup)

    # If we found a price but availability check was inconclusive, trust the price.
    if result["price"] is not None and not result["in_stock"]:
        # Re-check: if stock element says out-of-stock explicitly, respect it.
        stock_tag = soup.select_one("p.stock.out-of-stock")
        if stock_tag is None:
            result["in_stock"] = True

    return result
