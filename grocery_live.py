"""Price Radar quick-commerce fetcher with safe mock fallback.

Blinkit, Zepto, Swiggy Instamart and BigBasket do not provide a general
public live-price API. Playwright scraping is best-effort and may be blocked.
"""
from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import quote

import scraper

logger = logging.getLogger(__name__)
_NAV_TIMEOUT_MS = 15_000

# Starter chips shown in the Price Radar grocery tab.
DAILY_ESSENTIALS = ["Milk", "Bread", "Eggs", "Atta", "Cooking Oil"]

SELECTORS = {
    "BigBasket": {
        "search_url": "https://www.bigbasket.com/ps/?q={query}",
        "product_tile": "div[qa*='product']",
        "title": "div[qa='product_name'], h3",
        "price": "span[qa='product_discount_price'], span:has-text('₹')",
        "image": "img",
    },
    "Blinkit": {
        "search_url": "https://blinkit.com/s/?q={query}",
        "product_tile": "div[data-test-id='plp-product']",
        "title": "div.plp-product__name",
        "price": "div.plp-product__price",
        "image": "img",
    },
    "Zepto": {
        "search_url": "https://www.zeptonow.com/search?query={query}",
        "product_tile": "a[href*='/pn/']",
        "title": "h5, [data-testid='product-card-name']",
        "price": "[data-testid='product-card-price'], span:has-text('₹')",
        "image": "img",
    },
    "Swiggy Instamart": {
        "search_url": "https://www.swiggy.com/instamart/search?query={query}",
        "product_tile": "div[data-testid='ItemWidgetContainer']",
        "title": "div.novMV",
        "price": "div:has-text('₹')",
        "image": "img",
    },
}

_DEFAULT_GEO = {"latitude": 19.0760, "longitude": 72.8777}


def _extract_price(text: str) -> Optional[float]:
    match = re.search(r"[\d,]+(?:\.\d+)?", (text or "").replace("₹", ""))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _scrape_platform(platform: str, query: str, geo: dict) -> list[dict]:
    cfg = SELECTORS.get(platform)
    if not cfg:
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning("Playwright unavailable; using mock grocery results.")
        return []

    search_url = cfg["search_url"].format(query=quote(query))
    results: list[dict] = []
    browser = context = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                geolocation=geo,
                permissions=["geolocation"],
                user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/124.0.0.0 Safari/537.36"),
                locale="en-IN",
            )
            page = context.new_page()
            page.goto(search_url, timeout=_NAV_TIMEOUT_MS, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            for tile in page.query_selector_all(cfg["product_tile"])[:8]:
                try:
                    title_el = tile.query_selector(cfg["title"])
                    price_el = tile.query_selector(cfg["price"])
                    img_el = tile.query_selector(cfg["image"])
                    if not (title_el and price_el):
                        continue
                    price = _extract_price(price_el.inner_text())
                    if price is None or price <= 0:
                        continue
                    results.append({
                        "platform": platform,
                        "title": title_el.inner_text().strip(),
                        "price": price,
                        "url": search_url,
                        "image_url": img_el.get_attribute("src") if img_el else "",
                        "rating": None,
                        "in_stock": 1,
                        "is_live": True,
                    })
                except Exception:
                    continue
    except Exception as exc:
        logger.warning("Live grocery scrape failed for %s (%s).", platform, type(exc).__name__)
        return []
    finally:
        if context is not None:
            try:
                context.close()
            except Exception:
                pass
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
    return results


def fetch_live_grocery_prices(
    query: str, lat: Optional[float] = None, lon: Optional[float] = None
) -> tuple[list[dict], bool]:
    if (lat is None) != (lon is None):
        raise ValueError("Latitude and longitude must be provided together.")
    if lat is None:
        geo = _DEFAULT_GEO.copy()
    else:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Latitude or longitude is outside its valid range.")
        geo = {"latitude": float(lat), "longitude": float(lon)}

    live_results: list[dict] = []
    for platform in SELECTORS:
        live_results.extend(_scrape_platform(platform, query, geo))

    mock_results = [
        r for r in scraper.generate_mock_results(query, "grocery")
        if r.get("platform") in SELECTORS
    ]
    if not live_results:
        for item in mock_results:
            item.setdefault("is_live", False)
        return mock_results, False

    scraped_platforms = {r["platform"] for r in live_results}
    for item in mock_results:
        if item.get("platform") not in scraped_platforms:
            item.setdefault("is_live", False)
            live_results.append(item)
    return sorted(live_results, key=lambda r: r["price"]), True


def search_groceries_live(query: str) -> list[dict]:
    """Compatibility wrapper expected by main_2.py; returns product rows."""
    results, is_live = fetch_live_grocery_prices(query)
    formatted = []
    for item in results:
        title = item.get("title") or item.get("name") or query.title()
        url = item.get("url") or item.get("link") or ""
        image_url = item.get("image_url") or item.get("image") or ""
        formatted.append({
            **item,
            "title": title,
            "name": title,
            "platform": item.get("platform", "Store"),
            "price": item.get("price", 0),
            "link": url,
            "url": url,
            "image": image_url,
            "image_url": image_url,
            "is_live": item.get("is_live", is_live),
        })
    return formatted


def best_deal(results: list[dict]) -> Optional[dict]:
    in_stock = [r for r in results if r.get("in_stock", 1)]
    pool = in_stock or results
    return min(pool, key=lambda r: r.get("price", float("inf"))) if pool else None
