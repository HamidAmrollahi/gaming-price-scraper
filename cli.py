#!/usr/bin/env python3
"""
Gaming Price Scout – Command-Line Interface
===========================================

Usage
-----
    python cli.py <url1> [<url2> ...]

Examples
--------
    # Single product
    python cli.py https://www.digikala.com/product/dkp-12345678/

    # Multiple products across both stores
    python cli.py \\
        https://www.digikala.com/product/dkp-12345678/ \\
        https://etechshop.ir/product/rtx-4070-super/ \\
        https://etechshop.ir/product/ryzen-5-7600x/

    # Load URLs from a text file (one per line)
    python cli.py $(cat urls.txt | tr '\\n' ' ')

Output
------
The tool prints a per-product summary table and then a best-price section
grouped by auto-detected gaming component category (GPU, CPU, RAM, …).
"""

from __future__ import annotations

import sys
import time
from typing import Any
from urllib.parse import urlparse

import requests

from scraper.config import DELAY_BETWEEN_REQUESTS, COMPONENT_KEYWORDS
from scraper.digikala_scraper import fetch_product_info as fetch_digikala
from scraper.etechshop_scraper import fetch_product_info as fetch_etechshop


# ---------------------------------------------------------------------------
# ANSI colours (degrade gracefully if terminal doesn't support them)
# ---------------------------------------------------------------------------

class _C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    CYAN    = "\033[96m"
    MAGENTA = "\033[95m"
    GREY    = "\033[90m"


def _supports_color() -> bool:
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _c(text: str, *codes: str) -> str:
    if not _supports_color():
        return text
    return "".join(codes) + text + _C.RESET


# ---------------------------------------------------------------------------
# Routing: decide which scraper to use based on URL hostname
# ---------------------------------------------------------------------------

def _detect_scraper(url: str):
    """Return the appropriate fetch function for a given URL."""
    host = urlparse(url).netloc.lower()
    if "digikala" in host:
        return fetch_digikala
    if "etechshop" in host:
        return fetch_etechshop
    return None


# ---------------------------------------------------------------------------
# Component category detection
# ---------------------------------------------------------------------------

def _detect_category(title: str) -> str:
    """Guess the gaming component category from a product title."""
    lower_title = title.lower()
    for category, keywords in COMPONENT_KEYWORDS.items():
        if any(kw in lower_title for kw in keywords):
            return category
    return "Other"


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_price(price: int | None, currency: str = "IRR") -> str:
    if price is None:
        return _c("N/A", _C.GREY)
    # Format with thousands separator, then append unit
    toman = price // 10
    formatted = f"{toman:,}"
    return _c(f"{formatted} تومان", _C.GREEN)


def _fmt_availability(in_stock: bool) -> str:
    if in_stock:
        return _c("✓ موجود", _C.GREEN)
    return _c("✗ ناموجود", _C.RED)


def _divider(char: str = "─", width: int = 72) -> str:
    return _c(char * width, _C.GREY)


# ---------------------------------------------------------------------------
# Main logic
# ---------------------------------------------------------------------------

def _fetch_all(urls: list[str]) -> list[dict[str, Any]]:
    """Fetch all URLs with polite delays and return a list of result dicts."""
    results: list[dict[str, Any]] = []
    session = requests.Session()

    for i, url in enumerate(urls):
        fetch_fn = _detect_scraper(url)
        if fetch_fn is None:
            results.append({
                "source": "unknown",
                "url": url,
                "product_id": None,
                "title": "Unsupported site",
                "price": None,
                "currency": "IRR",
                "in_stock": False,
                "error": "No scraper available for this domain.",
            })
            continue

        print(
            f"  {_c('→', _C.CYAN)} [{i + 1}/{len(urls)}] Fetching: "
            f"{_c(url[:70], _C.GREY)}{'…' if len(url) > 70 else ''}",
            flush=True,
        )

        data = fetch_fn(url, session=session)
        data["category"] = _detect_category(data.get("title", ""))
        results.append(data)

        # Polite delay – skip after last request
        if i < len(urls) - 1:
            time.sleep(DELAY_BETWEEN_REQUESTS)

    return results


def _print_product_table(results: list[dict[str, Any]]) -> None:
    """Print a clean per-product summary table."""
    print()
    print(_c("┌" + "─" * 70 + "┐", _C.CYAN))
    print(_c("│", _C.CYAN) + _c(f"  {'نتایج محصولات':^68}", _C.BOLD) + _c("│", _C.CYAN))
    print(_c("└" + "─" * 70 + "┘", _C.CYAN))
    print()

    for idx, r in enumerate(results, start=1):
        src_label = {
            "digikala": _c("Digikala", _C.MAGENTA),
            "etechshop": _c("eTechShop", _C.YELLOW),
        }.get(r.get("source", ""), _c(r.get("source", "?"), _C.GREY))

        print(f"  {_c(str(idx), _C.BOLD + _C.CYAN)}.  [{src_label}]  "
              f"{_c(r.get('category', 'Other'), _C.YELLOW)}")
        print(f"      {_c('نام محصول:', _C.GREY)} {r.get('title', '—')}")

        if r.get("error"):
            print(f"      {_c('خطا:', _C.RED)} {r['error']}")
        else:
            print(f"      {_c('قیمت:', _C.GREY)}     {_fmt_price(r.get('price'))}")
            print(f"      {_c('وضعیت:', _C.GREY)}    {_fmt_availability(r.get('in_stock', False))}")

        pid = r.get("product_id")
        if pid:
            print(f"      {_c('شناسه:', _C.GREY)}     {_c(str(pid), _C.GREY)}")

        print(_divider())


def _print_best_prices(results: list[dict[str, Any]]) -> None:
    """Group results by category and print the best (lowest) price per group."""
    # Filter to only priced, available products
    available = [
        r for r in results
        if r.get("price") is not None and r.get("in_stock") and not r.get("error")
    ]

    if not available:
        print(f"\n  {_c('هیچ محصول موجودی با قیمت مشخص یافت نشد.', _C.RED)}\n")
        return

    # Group by category
    categories: dict[str, list[dict[str, Any]]] = {}
    for r in available:
        cat = r.get("category", "Other")
        categories.setdefault(cat, []).append(r)

    print()
    print(_c("  ╔══════════════════════════════════════════════════╗", _C.CYAN))
    print(_c("  ║", _C.CYAN) + _c("         بهترین قیمت برای هر قطعه            ", _C.BOLD) + _c("║", _C.CYAN))
    print(_c("  ╚══════════════════════════════════════════════════╝", _C.CYAN))
    print()

    for cat, items in sorted(categories.items()):
        best = min(items, key=lambda x: x["price"])  # lowest price
        print(f"  {_c('▸', _C.CYAN)} {_c(cat, _C.BOLD + _C.YELLOW)}")
        print(f"      {_c('بهترین قیمت:', _C.GREY)} {_fmt_price(best['price'])}")
        print(f"      {_c('محصول:', _C.GREY)}       {best['title']}")
        src = best.get("source", "")
        print(f"      {_c('فروشگاه:', _C.GREY)}     {src}")
        print(f"      {_c('لینک:', _C.GREY)}        {_c(best['url'], _C.GREY)}")

        # Show alternatives if more than one option
        others = [r for r in items if r is not best]
        if others:
            print(f"      {_c('گزینه‌های دیگر:', _C.GREY)}")
            for o in sorted(others, key=lambda x: x["price"]):
                diff = o["price"] - best["price"]
                diff_pct = (diff / best["price"]) * 100 if best["price"] else 0
                print(
                    f"        • {_fmt_price(o['price'])}  "
                    f"({_c(f'+{diff_pct:.1f}%', _C.RED)})  "
                    f"{_c(o['title'][:50], _C.GREY)}"
                )
        print()


def main(argv: list[str] | None = None) -> None:
    args = argv if argv is not None else sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    urls = [u.strip() for u in args if u.strip()]

    print()
    print(_c("  ╔═══════════════════════════════════════╗", _C.MAGENTA))
    print(_c("  ║   🎮  Gaming Price Scout  🎮          ║", _C.MAGENTA))
    print(_c("  ╚═══════════════════════════════════════╝", _C.MAGENTA))
    print(f"\n  در حال بررسی {_c(str(len(urls)), _C.BOLD)} محصول …\n")

    results = _fetch_all(urls)

    _print_product_table(results)
    _print_best_prices(results)

    # Summary counts
    ok    = sum(1 for r in results if not r.get("error") and r.get("price"))
    err   = sum(1 for r in results if r.get("error"))
    nopr  = sum(1 for r in results if not r.get("error") and not r.get("price"))
    print(
        f"  {_c('خلاصه:', _C.BOLD)} "
        f"{_c(str(ok), _C.GREEN)} موفق  |  "
        f"{_c(str(nopr), _C.YELLOW)} بدون قیمت  |  "
        f"{_c(str(err), _C.RED)} خطا\n"
    )


if __name__ == "__main__":
    main()
