"""
gaming-price-scout – scraper package
"""

from scraper.digikala_scraper import fetch_product_info as fetch_digikala
from scraper.etechshop_scraper import fetch_product_info as fetch_etechshop

__all__ = ["fetch_digikala", "fetch_etechshop"]
