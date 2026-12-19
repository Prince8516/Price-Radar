"""
scraper.py — Price Radar | Live Scraping + Category Detection + Mock Pricing Engine
====================================================================================
Provides:
  • PRICE_BOUNDS            — display price range (min, max) per category
  • detect_category()       — keyword-based category classifier
  • scrape_all()            — best-effort live scrape (Amazon + Flipkart) with
                               automatic mock fallback for any platform that
                               fails, is blocked, or isn't scraped live
  • generate_mock_results() — fully synthetic, per-query-stable price estimates
                               for every platform relevant to the category

This module is intentionally defensive: scrape_all() is guaranteed to return
usable results even with no network access, since Amazon/Flipkart routinely
block scripted requests (captchas, 503s, layout changes, etc.).
"""

from __future__ import annotations

import random
import re
from typing import Optional

import requests

try:
    from bs4 import BeautifulSoup
    _HAS_BS4 = True
except ImportError:
    _HAS_BS4 = False

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}
_TIMEOUT = 6  # seconds — fail fast, mock fallback covers the rest


# ─────────────────────────────────────────────────────────────────────────────
# Category detection
# ─────────────────────────────────────────────────────────────────────────────
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "electronics": [
        "phone", "mobile", "smartphone", "5g", "galaxy", "vivo", "oppo", "redmi",
        "realme", "iphone", "oneplus", "nothing phone", "laptop", "notebook",
        "earbuds", "earphone", "headphone", "rockerz", "buds", "tv", "television",
        "tablet", "ipad", "smartwatch", "watch", "camera", "speaker", "charger",
        "powerbank", "power bank", "processor", "monitor", "keyboard", "mouse",
        "router", "console", "playstation", "xbox",
    ],
    "grocery": [
        "milk", "atta", "flour", "rice", "dal", "oil", "ghee", "sugar", "salt",
        "noodles", "maggi", "bread", "biscuit", "chocolate", "tea", "coffee",
        "spice", "masala", "snack", "chips", "juice", "cold drink", "soda",
        "egg", "paneer", "curd", "yogurt", "cereal", "oats", "honey", "jam",
        "pickle", "namkeen", "dairy milk", "cadbury",
    ],
    "personal_care": [
        "shampoo", "soap", "facewash", "face wash", "moisturizer", "moisturiser",
        "lotion", "cream", "sunscreen", "deodorant", "perfume", "toothpaste",
        "toothbrush", "razor", "shaving", "conditioner", "serum", "lipstick",
        "makeup", "sanitizer", "handwash", "body wash", "hair oil", "nivea",
        "himalaya", "dove",
    ],
    "home": [
        "cooker", "mixer", "grinder", "kettle", "toaster", "iron", "vacuum",
        "fan", "cooler", "heater", "furniture", "mattress", "pillow", "blanket",
        "curtain", "utensil", "cookware", "pan", "pot", "bottle", "container",
        "bajaj", "prestige", "philips", "bulb", "light", "lamp",
    ],
}

PRICE_BOUNDS: dict[str, tuple[float, float]] = {
    "electronics":   (500, 150000),
    "grocery":       (10, 2000),
    "personal_care": (50, 2000),
    "home":          (200, 20000),
    "general":       (50, 50000),
}

# Which platforms are plausible sources for each category.
_PLATFORMS_BY_CATEGORY: dict[str, list[str]] = {
    "electronics":   ["Amazon", "Flipkart"],
    "grocery":       ["Amazon", "Flipkart", "BigBasket", "Blinkit", "Zepto", "Swiggy Instamart"],
    "personal_care": ["Amazon", "Flipkart", "BigBasket", "Blinkit", "Zepto"],
    "home":          ["Amazon", "Flipkart", "BigBasket"],
    "general":       ["Amazon", "Flipkart", "BigBasket", "Blinkit", "Zepto", "Swiggy Instamart"],
}

_PLATFORM_URLS: dict[str, str] = {
    "Amazon":           "https://www.amazon.in",
    "Flipkart":         "https://www.flipkart.com",
    "BigBasket":        "https://www.bigbasket.com",
    "Blinkit":          "https://blinkit.com",
    "Zepto":            "https://www.zeptonow.com",
    "Swiggy Instamart": "https://www.swiggy.com/instamart",
}


def detect_category(query: str) -> str:
    """Classify a free-text search query into one of PRICE_BOUNDS' keys."""
    q = query.lower().strip()
    best_cat, best_hits = "general", 0
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in q)
        if hits > best_hits:
            best_cat, best_hits = cat, hits
    return best_cat


# ─────────────────────────────────────────────────────────────────────────────
# Mock price generation (stable per-query, slightly noisy per-call)
# ─────────────────────────────────────────────────────────────────────────────
def _base_price_for_query(query: str, category: str) -> float:
    """Deterministic-ish base price derived from the query text, clamped to
    the category's PRICE_BOUNDS so unfamiliar products still look plausible."""
    lo, hi = PRICE_BOUNDS.get(category, PRICE_BOUNDS["general"])
    seed = sum(ord(c) for c in query.lower().strip()) + len(query)
    rng = random.Random(seed)
    # Log-ish spread so common cheap items don't get pushed to the top of range
    span = rng.random() ** 1.8
    return round(lo + span * (hi - lo), 2)


def _platform_multiplier(rng: random.Random) -> float:
    return round(rng.uniform(0.92, 1.09), 4)


def generate_mock_results(query: str, category: Optional[str] = None) -> list[dict]:
    """Synthesize a plausible multi-platform result set for any query.

    Always returns at least one result per relevant platform for the given
    (or auto-detected) category, with realistic title/price/rating fields
    matching what main.py's render_product_card() expects.
    """
    category = category or detect_category(query)
    platforms = _PLATFORMS_BY_CATEGORY.get(category, _PLATFORMS_BY_CATEGORY["general"])
    base_price = _base_price_for_query(query, category)
    title_query = query.strip().title()

    results: list[dict] = []
    for platform in platforms:
        rng = random.Random(hash((query.lower().strip(), platform)) & 0xFFFFFFFF)
        price = round(base_price * _platform_multiplier(rng), 2)
        results.append({
            "platform": platform,
            "title": f"{title_query} — {platform} Listing",
            "price": price,
            "url": _PLATFORM_URLS.get(platform, ""),
            "image_url": "",
            "rating": round(rng.uniform(3.7, 4.8), 1),
            "in_stock": 1 if rng.random() > 0.05 else 0,
        })
    return results


# ─────────────────────────────────────────────────────────────────────────────
# Live scraping (best-effort; falls back to mock per-platform on any failure)
# ─────────────────────────────────────────────────────────────────────────────
def _extract_price(text: str) -> Optional[float]:
    match = re.search(r"[\d,]+(?:\.\d+)?", text.replace("\u20b9", "").replace("₹", ""))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _scrape_amazon(query: str) -> Optional[dict]:
    if not _HAS_BS4:
        return None
    try:
        url = f"https://www.amazon.in/s?k={requests.utils.quote(query)}"
        resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        item = soup.select_one("div[data-component-type='s-search-result']")
        if not item:
            return None
        title_el = item.select_one("h2 span") or item.select_one("h2 a span")
        price_el = item.select_one("span.a-price > span.a-offscreen")
        link_el = item.select_one("h2 a")
        img_el = item.select_one("img.s-image")
        rating_el = item.select_one("span.a-icon-alt")
        if not (title_el and price_el):
            return None
        price = _extract_price(price_el.get_text())
        if not price:
            return None
        return {
            "platform": "Amazon",
            "title": title_el.get_text(strip=True),
            "price": price,
            "url": "https://www.amazon.in" + link_el["href"] if link_el else "https://www.amazon.in",
            "image_url": img_el["src"] if img_el else "",
            "rating": _extract_price(rating_el.get_text()) if rating_el else None,
            "in_stock": 1,
        }
    except Exception:
        return None


def _scrape_flipkart(query: str) -> Optional[dict]:
    if not _HAS_BS4:
        return None
    try:
        url = f"https://www.flipkart.com/search?q={requests.utils.quote(query)}"
        resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        price_el = soup.find(string=re.compile(r"₹[\d,]+"))
        if not price_el:
            return None
        price = _extract_price(str(price_el))
        title_el = soup.select_one("a[title]")
        img_el = soup.select_one("img[src]")
        if not price:
            return None
        return {
            "platform": "Flipkart",
            "title": title_el["title"] if title_el and title_el.has_attr("title") else query.title(),
            "price": price,
            "url": "https://www.flipkart.com",
            "image_url": img_el["src"] if img_el else "",
            "rating": None,
            "in_stock": 1,
        }
    except Exception:
        return None


def scrape_all(query: str) -> tuple[list[dict], str]:
    """Attempt live scraping of Amazon & Flipkart; fill every other relevant
    platform (and any live scrape that failed/was blocked) with estimated
    mock data. ALWAYS returns a non-empty result list — never raises.
    """
    category = detect_category(query)
    mock = generate_mock_results(query, category)

    live_by_platform: dict[str, dict] = {}
    for scraper_fn in (_scrape_amazon, _scrape_flipkart):
        try:
            result = scraper_fn(query)
        except Exception:
            result = None
        if result:
            live_by_platform[result["platform"]] = result

    results = [
        live_by_platform.get(r["platform"], r)
        for r in mock
    ]
    return results, category
