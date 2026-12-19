import os
import re
import statistics
import urllib.parse
from typing import List, Dict, Any

import requests
from dotenv import load_dotenv

# Automatically load .env from project root
load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "").strip()

# Trusted Indian e-commerce stores
TRUSTED_PLATFORMS = {
    "amazon": ("Amazon", "https://www.amazon.in/s?k={q}"),
    "flipkart": ("Flipkart", "https://www.flipkart.com/search?q={q}"),
    "croma": ("Croma", "https://www.croma.com/searchB?q={q}"),
    "reliance digital": ("Reliance Digital", "https://www.reliancedigital.in/search?q={q}"),
    "vijay sales": ("Vijay Sales", "https://www.vijaysales.com/search/{q}"),
    "tata cliq": ("Tata CLiQ", "https://www.tatacliq.com/search/?searchCategory=all&text={q}"),
    "jiomart": ("JioMart", "https://www.jiomart.com/search/{q}"),
    "myntra": ("Myntra", "https://www.myntra.com/{q}"),
    "ajio": ("Ajio", "https://www.ajio.com/search/?text={q}"),
}

# Spam / B2B / refurbished sellers to drop
BLACKLIST_SELLERS = {
    "tradeindia",
    "indiamart",
    "ubuy",
    "spareoninfo",
    "fonezone",
    "cashify",
    "olx",
    "quikr",
    "alibaba",
    "dhgate",
    "desertcart",
    "tecpro",
}

# Accessory keywords to exclude unless user explicitly searches for them
ACCESSORY_KEYWORDS = {
    "cover",
    "case",
    "back cover",
    "screen guard",
    "tempered",
    "glass",
    "protector",
    "skin",
    "sticker",
    "pouch",
    "charger",
    "adapter",
    "cable",
    "battery",
    "replacement",
    "spare",
    "refurbished",
    "used",
    "second hand",
    "pre-owned",
    "box only",
}


def _parse_price(raw_price: Any) -> float | None:
    """Convert price strings like '₹15,999.00' into float."""
    if raw_price is None:
        return None
    if isinstance(raw_price, (int, float)):
        return float(raw_price)
    cleaned = re.sub(r"[^\d.]", "", str(raw_price))
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _match_trusted_platform(source: str) -> tuple[str, str] | None:
    """Return (Display Name, Direct Search URL Template) if seller is trusted."""
    src_lower = (source or "").lower()
    for key, info in TRUSTED_PLATFORMS.items():
        if key in src_lower:
            return info
    return None


def _is_blacklisted(source: str, title: str) -> bool:
    combined = f"{source} {title}".lower()
    return any(bad in combined for bad in BLACKLIST_SELLERS)


def _is_unwanted_accessory(query: str, title: str) -> bool:
    q_lower = query.lower()
    t_lower = title.lower()
    for kw in ACCESSORY_KEYWORDS:
        if kw in t_lower and kw not in q_lower:
            return True
    return False


def _title_matches_query(query: str, title: str) -> bool:
    """Ensure main query tokens appear in the product title."""
    tokens = [t for t in re.findall(r"[a-z0-9]+", query.lower()) if len(t) >= 2]
    if not tokens:
        return True
    t_lower = title.lower()
    matched = sum(1 for tok in tokens if tok in t_lower)
    # Require at least 60% of query tokens to appear in title
    return (matched / len(tokens)) >= 0.6


def _filter_price_outliers(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drop fake/extremely low or absurdly high price outliers using median."""
    prices = [x["price"] for x in items if x.get("price") and x["price"] > 0]
    if len(prices) < 3:
        return items
    med = statistics.median(prices)
    low_bound = med * 0.40   # drop anything < 40% of median (kills ₹85 phone bugs)
    high_bound = med * 2.50  # drop absurdly inflated listings
    filtered = [x for x in items if low_bound <= x["price"] <= high_bound]
    return filtered if filtered else items


def fetch_ecommerce_prices(query: str, limit: int = 12) -> tuple[List[Dict[str, Any]], bool]:
    """
    Fetch cleaned, live e-commerce prices from SerpApi Google Shopping (India).
    Returns: (results_list, is_live)
    """
    if not SERPAPI_KEY:
        return [], False

    params = {
        "engine": "google_shopping",
        "q": query,
        "gl": "in",
        "hl": "en",
        "location": "Mumbai, Maharashtra, India",
        "api_key": SERPAPI_KEY,
    }

    try:
        resp = requests.get("https://serpapi.com/search.json", params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[ecommerce_live] SerpApi error: {e}")
        return [], False

    raw_results = data.get("shopping_results", [])
    if not raw_results:
        return [], False

    encoded_q = urllib.parse.quote_plus(query)
    cleaned_items: List[Dict[str, Any]] = []

    for item in raw_results:
        title = item.get("title", "").strip()
        source = item.get("source", "").strip()
        price = item.get("extracted_price") or _parse_price(item.get("price"))

        if not title or not price:
            continue
        if _is_blacklisted(source, title):
            continue
        if _is_unwanted_accessory(query, title):
            continue
        if not _title_matches_query(query, title):
            continue

        trusted = _match_trusted_platform(source)
        # Keep trusted stores with direct store links; others are skipped to keep accuracy high
        if not trusted:
            continue

        display_platform, url_template = trusted
        direct_link = url_template.format(q=encoded_q)

        cleaned_items.append({
            "platform": display_platform,
            "product": title,
            "price": round(float(price), 2),
            "rating": item.get("rating", "N/A"),
            "link": direct_link,
            "thumbnail": item.get("thumbnail", ""),
            "is_live": True,
        })

    # Apply outlier filtering
    cleaned_items = _filter_price_outliers(cleaned_items)

    # Sort lowest price first & keep top results
    cleaned_items.sort(key=lambda x: x["price"])
    return cleaned_items[:limit], bool(cleaned_items)



# ============================================================
# COMPATIBILITY FUNCTION FOR PRICE RADAR
# ============================================================

def search_ecommerce_live(
    query: str,
    limit: int = 12,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    Public interface expected by main_2_v2.py.
    Returns a list of cleaned product dictionaries.
    """

    if not query or not str(query).strip():
        return []

    try:
        results, is_live = fetch_ecommerce_prices(
            query=str(query).strip(),
            limit=limit
        )

        for item in results:
            item["is_live"] = is_live

        return results

    except Exception as e:
        print(f"[ecommerce_live] Search error: {e}")
        return []