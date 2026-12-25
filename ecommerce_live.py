import os
import re
import statistics
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from dotenv import load_dotenv

from product_matcher import is_exact_product_match

_SERPAPI_ENDPOINT = "https://serpapi.com/search.json"
_DEFAULT_LOCATION = "Mumbai, Maharashtra, India"

# Trusted Indian e-commerce stores -> (Display Name, Direct Store Search URL)
TRUSTED_PLATFORMS: Dict[str, Tuple[str, str]] = {
    "amazon": ("Amazon", "https://www.amazon.in/s?k={q_plus}"),
    "flipkart": ("Flipkart", "https://www.flipkart.com/search?q={q_plus}"),
    "croma": ("Croma", "https://www.croma.com/searchB?q={q_plus}"),
    "reliance digital": ("Reliance Digital", "https://www.reliancedigital.in/search?q={q_plus}"),
    "vijay sales": ("Vijay Sales", "https://www.vijaysales.com/search/{q_path}"),
    "tata cliq": ("Tata CLiQ", "https://www.tatacliq.com/search/?searchCategory=all&text={q_plus}"),
    "jiomart": ("JioMart", "https://www.jiomart.com/search/{q_path}"),
    "myntra": ("Myntra", "https://www.myntra.com/{q_dash}"),
    "ajio": ("Ajio", "https://www.ajio.com/search/?text={q_plus}"),
}

# Spam / B2B / refurbished sellers to drop
BLACKLIST_SELLERS = {
    "tradeindia",
    "indiamart",
    "ubuy",
    "spareoninfo",
    "sparesonly",
    "fonezone",
    "cashify",
    "olx",
    "quikr",
    "alibaba",
    "dhgate",
    "desertcart",
    "tecpro",
    "ovantica",
    "ibhejo",
    "lowestrate",
}


def _get_serpapi_key() -> str:
    """Load SERPAPI_KEY from .env / environment, falling back to st.secrets."""
    load_dotenv(Path(__file__).with_name(".env"))
    load_dotenv()
    key = os.getenv("SERPAPI_KEY", "").strip()
    if key:
        return key
    try:
        import streamlit as st

        secret_val = st.secrets.get("SERPAPI_KEY", "")
        if secret_val:
            return str(secret_val).strip()
    except Exception:
        pass
    return ""

def get_amazon_tag() -> str:
    tag = os.getenv("AMAZON_TAG", "").strip()
    if not tag:
        try:
            import streamlit as st
            tag = str(st.secrets.get("AMAZON_TAG", "")).strip()
        except Exception:
            pass
    return tag


def build_affiliate_link(platform: str, url: str) -> str:
    """Wrap outbound store links with affiliate tracking tags when configured."""
    if platform.lower() == "amazon":
        tag = get_amazon_tag()
        if tag and "tag=" not in url:
            sep = "&" if "?" in url else "?"
            return f"{url}{sep}tag={tag}"
    return url


def _parse_price(raw_price: Any) -> Optional[float]:
    """Convert price strings like '₹15,999.00' into positive float."""
    if raw_price is None:
        return None
    if isinstance(raw_price, (int, float)):
        val = float(raw_price)
        return val if val > 0 else None
    cleaned = re.sub(r"[^\d.]", "", str(raw_price))
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return val if val > 0 else None
    except ValueError:
        return None


def _match_trusted_platform(source: str) -> Optional[Tuple[str, str]]:
    """Return (Display Name, Direct Search URL Template) if seller is trusted."""
    src_lower = (source or "").lower()
    for key, info in TRUSTED_PLATFORMS.items():
        if key in src_lower:
            return info
    return None


def _is_blacklisted(source: str, title: str) -> bool:
    combined = f"{source} {title}".lower()
    return any(bad in combined for bad in BLACKLIST_SELLERS)


def _format_store_url(url_template: str, query: str) -> str:
    clean_q = query.strip()
    q_plus = urllib.parse.quote_plus(clean_q)
    q_path = urllib.parse.quote(clean_q)
    q_dash = urllib.parse.quote(re.sub(r"\s+", "-", clean_q.lower()))
    return url_template.format(q_plus=q_plus, q_path=q_path, q_dash=q_dash, q=q_plus)


def _filter_price_outliers(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Drop fake/extremely low or absurdly high price outliers using median."""
    prices = [float(x["price"]) for x in items if (x.get("price") or 0) > 0]
    if len(prices) < 3:
        return items
    med = statistics.median(prices)
    low_bound = med * 0.25   # drop anything < 40% of median
    high_bound = med * 3.00  # drop absurdly inflated listings
    filtered = [x for x in items if low_bound <= float(x["price"]) <= high_bound]
    return filtered


def get_ecommerce_store_links(query: str) -> List[Tuple[str, str]]:
    """Return direct 1-click search URLs for trusted Indian e-commerce stores."""
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    return [
        (display_name, _format_store_url(url_template, clean_q))
        for display_name, url_template in TRUSTED_PLATFORMS.values()
    ]


def fetch_ecommerce_prices(query: str, limit: int = 12) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Fetch cleaned, live e-commerce prices from SerpApi Google Shopping (India).
    Never returns mock/simulated prices on failure.
    Returns: (results_list, is_live)
    """
    clean_query = (query or "").strip()
    if not clean_query:
        return [], False

    api_key = _get_serpapi_key()
    if not api_key:
        return [], False

    params = {
        "engine": "google_shopping",
        "q": clean_query,
        "gl": "in",
        "hl": "en",
        "location": _DEFAULT_LOCATION,
        "num": 30,
        "api_key": api_key,
    }

    try:
        resp = requests.get(_SERPAPI_ENDPOINT, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[ecommerce_live] SerpApi error: {e}")
        return [], False

    raw_results = data.get("shopping_results", [])
    if not raw_results:
        return [], False

    cleaned_items: List[Dict[str, Any]] = []

    for item in raw_results:
        title = str(item.get("title") or "").strip()
        source = str(item.get("source") or "").strip()
        price = _parse_price(item.get("extracted_price")) or _parse_price(item.get("price"))

        if not title or not source or price is None or price <= 0:
            continue
        if _is_blacklisted(source, title):
            continue

        is_match, match_score = is_exact_product_match(clean_query, title)
        if not is_match:
            continue

        trusted = _match_trusted_platform(source)
        if not trusted:
            continue

        display_platform, url_template = trusted
        direct_link = _format_store_url(url_template, title)
        direct_link = build_affiliate_link(display_platform, direct_link)

        cleaned_items.append({
            "platform": display_platform,
            "product": title,
            "title": title,
            "price": round(float(price), 2),
            "match_score": float(match_score),
            "rating": item.get("rating"),
            "link": direct_link,
            "url": direct_link,
            "thumbnail": str(item.get("thumbnail") or "").strip(),
            "image": str(item.get("thumbnail") or "").strip(),
            "is_live": True,
        })

    cleaned_items = _filter_price_outliers(cleaned_items)
    cleaned_items.sort(key=lambda x: x["price"])
    return cleaned_items[:limit], bool(cleaned_items)


def search_ecommerce_live(
    query: str,
    limit: int = 12,
    **kwargs,
) -> List[Dict[str, Any]]:
    """
    Public interface expected by main_2_v2.py.
    Returns a list of cleaned live product dictionaries (empty if unavailable).
    """
    if not query or not str(query).strip():
        return []

    try:
        results, is_live = fetch_ecommerce_prices(
            query=str(query).strip(),
            limit=limit,
        )
        if not is_live:
            return []
        for item in results:
            item["is_live"] = True
        return results
    except Exception as e:
        print(f"[ecommerce_live] Search error: {e}")
        return []
