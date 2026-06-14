"""
Central configuration for the Gaming Price Scout scraper.
Adjust these values to tune scraping behaviour without touching other modules.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# HTTP settings
# ---------------------------------------------------------------------------

# Realistic browser User-Agent so requests are less likely to be blocked.
USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Seconds to wait for a server response before giving up.
REQUEST_TIMEOUT: int = 15

# Polite delay (seconds) between consecutive HTTP requests to the *same* host.
# Increase this value if you notice 429 / rate-limit responses.
DELAY_BETWEEN_REQUESTS: float = 2.0

# ---------------------------------------------------------------------------
# HTTP headers sent with every request
# ---------------------------------------------------------------------------

DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;"
        "q=0.9,image/webp,*/*;q=0.8"
    ),
    "Accept-Encoding": "gzip, deflate, br",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

# ---------------------------------------------------------------------------
# Currency
# ---------------------------------------------------------------------------

DEFAULT_CURRENCY: str = "IRR"

# ---------------------------------------------------------------------------
# Gaming component keywords (Persian + English) used for auto-categorisation.
# Keys are canonical category names; values are keyword lists (lowercase).
# ---------------------------------------------------------------------------

COMPONENT_KEYWORDS: dict[str, list[str]] = {
    "GPU": [
        "gpu", "گرافیک", "graphic", "vga", "rtx", "gtx", "rx ", "radeon",
        "geforce", "nvidia", "amd gpu",
    ],
    "CPU": [
        "cpu", "پردازنده", "processor", "ryzen", "core i", "intel core",
        "amd ryzen", "thread",
    ],
    "RAM": [
        "ram", "رم", "memory", "ddr4", "ddr5", "dimm", "sodimm",
        "حافظه رم",
    ],
    "SSD": [
        "ssd", "nvme", "m.2", "solid state", "حافظه ssd", "اس اس دی",
    ],
    "HDD": [
        "hdd", "hard disk", "hard drive", "هارد دیسک", "هارد",
    ],
    "Motherboard": [
        "motherboard", "مادربرد", "mainboard", "مین‌برد",
    ],
    "PSU": [
        "psu", "power supply", "منبع تغذیه", "پاور",
    ],
    "Case": [
        "case", "کیس", "chassis", "tower",
    ],
    "Cooler": [
        "cooler", "خنک‌کننده", "cooling", "fan", "aio", "liquid cool",
    ],
    "Monitor": [
        "monitor", "مانیتور", "display", "نمایشگر",
    ],
}
