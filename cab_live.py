"""
cab_live.py — Price Radar | Ride Deep-Links + Distance-Based Fare Estimator
=============================================================================
IMPORTANT — set expectations correctly before wiring this into the UI:

Uber, Ola, and Rapido do NOT expose a public "get me today's live fare"
endpoint for arbitrary third-party use. Uber's real-time Price Estimate
API exists but requires a signed partner agreement and OAuth app review —
it's not something you can call from a hobby project. Ola and Rapido have
no public fare API at all.

What this module honestly provides:
  1. Road-adjusted distance estimated from Haversine distance.
  2. Real, working deep links that open each rider app pre-filled with
     pickup/drop (Uber's is officially documented; Ola/Rapido's are
     unofficial but widely-used community-known URL schemes — they can
     change without notice).
  3. A transparent fare *estimate* built from public, well-known per-km /
     per-minute / base-fare rate cards plus a time-of-day surge heuristic —
     labeled as an estimate, not a scraped live price, because that's what
     it actually is.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json
import time


# ─────────────────────────────────────────────────────────────────────────────
# Distance
# ─────────────────────────────────────────────────────────────────────────────
_ROAD_DISTANCE_FACTOR = 1.25


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Estimate road kilometres as 1.25 times the straight-line distance."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    straight_line_km = R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return straight_line_km * _ROAD_DISTANCE_FACTOR


# ─────────────────────────────────────────────────────────────────────────────
# Deep links — open the rider's own app to actually book, with real pricing
# ─────────────────────────────────────────────────────────────────────────────
def uber_deep_link(pickup_lat: float, pickup_lon: float,
                    drop_lat: float, drop_lon: float,
                    pickup_nickname: str = "Pickup",
                    drop_nickname: str = "Drop-off") -> str:
    """Uber's officially documented Universal Link — opens the Uber app (or
    web fallback) with the trip pre-filled so the rider sees Uber's own
    real-time price before confirming."""
    return (
        "https://m.uber.com/ul/?action=setPickup"
        f"&pickup[latitude]={pickup_lat}&pickup[longitude]={pickup_lon}"
        f"&pickup[nickname]={pickup_nickname.replace(' ', '%20')}"
        f"&dropoff[latitude]={drop_lat}&dropoff[longitude]={drop_lon}"
        f"&dropoff[nickname]={drop_nickname.replace(' ', '%20')}"
    )


def ola_deep_link(pickup_lat: float, pickup_lon: float,
                   drop_lat: float, drop_lon: float) -> str:
    """Community-known Ola intent scheme (unofficial — not published/guaranteed
    by Ola, may change). Falls back gracefully to the Ola web app."""
    return (
        "https://book.olacabs.com/?"
        f"pickup_lat={pickup_lat}&pickup_lng={pickup_lon}"
        f"&drop_lat={drop_lat}&drop_lng={drop_lon}"
    )


def rapido_deep_link(pickup_lat: float, pickup_lon: float,
                      drop_lat: float, drop_lon: float) -> str:
    """Rapido has no documented web deep-link; this points to their site
    with coordinates as query params for reference — actual booking still
    happens in-app. Treat as a placeholder for a manual booking flow."""
    return (
        "https://rapido.bike/?"
        f"pickup_lat={pickup_lat}&pickup_lng={pickup_lon}"
        f"&drop_lat={drop_lat}&drop_lng={drop_lon}"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Fare estimation (transparent model, not a scraped live price)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class RideEstimate:
    platform: str
    service: str
    icon: str
    color: str
    base_fare: float
    distance_cost: float
    surge_multiplier: float
    min_fare: float
    final_fare: float
    description: str
    deep_link: str
    is_cheapest: bool = False
    is_costliest: bool = False


# (base_fare, per_km, per_min, min_fare) — indicative Indian-metro rate cards
_RATE_CARDS: dict[str, dict[str, tuple]] = {
    "Uber":   {"UberGo": (50, 12, 1.5, 80), "Premier": (70, 16, 2.0, 120)},
    "Ola":    {"Ola Mini": (45, 11, 1.4, 75), "Ola Prime": (65, 15, 1.9, 110)},
    "Rapido": {"Bike": (20, 6, 0.8, 30), "Auto": (30, 9, 1.0, 45)},
}
_PLATFORM_META = {
    "Uber":   {"icon": "🚗", "color": "#000000"},
    "Ola":    {"icon": "🚕", "color": "#3ac1a3"},
    "Rapido": {"icon": "🏍️", "color": "#fbc02d"},
}


def _time_of_day_surge(now: Optional[datetime] = None) -> float:
    """Simple, transparent heuristic: rush hours get a modest surge factor.
    This is NOT live surge data — no public API exposes that — it's a
    stated assumption so the UI can show *something* time-sensitive."""
    now = now or datetime.now()
    h = now.hour
    if 8 <= h <= 10 or 18 <= h <= 21:
        return 1.4
    if 23 <= h or h <= 5:
        return 1.15
    return 1.0


def estimate_all_fares(
    pickup_lat: float, pickup_lon: float,
    drop_lat: float, drop_lon: float,
    surge_override: Optional[float] = None,
) -> list[RideEstimate]:
    distance_km = haversine_distance(pickup_lat, pickup_lon, drop_lat, drop_lon)
    surge = surge_override if surge_override is not None else _time_of_day_surge()

    deep_links = {
        "Uber":   uber_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon),
        "Ola":    ola_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon),
        "Rapido": rapido_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon),
    }

    estimates: list[RideEstimate] = []
    for platform, services in _RATE_CARDS.items():
        for service, (base, per_km, per_min, min_fare) in services.items():
            distance_cost = distance_km * per_km
            time_cost = (distance_km / 25 * 60) * per_min  # assume ~25 km/h avg
            raw_fare = base + distance_cost + time_cost
            final_fare = max(raw_fare * surge, min_fare)
            estimates.append(RideEstimate(
                platform=platform,
                service=service,
                icon=_PLATFORM_META[platform]["icon"],
                color=_PLATFORM_META[platform]["color"],
                base_fare=round(base, 2),
                distance_cost=round(distance_cost + time_cost, 2),
                surge_multiplier=round(surge, 2),
                min_fare=min_fare,
                final_fare=round(final_fare, 2),
                description=f"{distance_km:.1f} km · est. {distance_km/25*60:.0f} min",
                deep_link=deep_links[platform],
            ))

    estimates.sort(key=lambda e: e.final_fare)
    if estimates:
        estimates[0].is_cheapest = True
        estimates[-1].is_costliest = True
    return estimates


# -----------------------------------------------------------------------------
# Compatibility adapter used by main_2.py
# -----------------------------------------------------------------------------
def _geocode_location(place: str) -> tuple[float, float]:
    """Resolve a user-entered place to coordinates using OpenStreetMap Nominatim.

    Mumbai is used as the default geographic context because Price Radar is
    configured for the Indian market. The result is an approximate match;
    users should enter area/station/city for better accuracy.
    """
    query = place if any(token in place.lower() for token in ("india", "mumbai", "maharashtra")) else f"{place}, Mumbai, Maharashtra, India"
    params = urlencode({"q": query, "format": "jsonv2", "limit": 1, "countrycodes": "in"})
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    request = Request(url, headers={"User-Agent": "PriceRadar/1.0 (fare-estimate feature)"})
    try:
        with urlopen(request, timeout=12) as response:
            results = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Location lookup failed for '{place}'. Check internet connection and try a more specific location. Details: {exc}") from exc
    if not results:
        raise ValueError(f"Could not find location '{place}'. Try adding the area, station, or city name.")
    return float(results[0]["lat"]), float(results[0]["lon"])


def get_live_cab_fares(pickup: str, drop: str) -> dict:
    """Return estimated fares plus links to check actual prices in rider apps.

    Important: the fare values are estimates, NOT provider live quotes.
    Actual current prices can only be confirmed in Uber/Ola/Rapido apps.
    """
    pickup_lat, pickup_lon = _geocode_location(pickup)
    # Nominatim asks clients to keep requests to at most one per second.
    time.sleep(1.05)
    drop_lat, drop_lon = _geocode_location(drop)

    estimates = estimate_all_fares(pickup_lat, pickup_lon, drop_lat, drop_lon)
    fares = [
        {
            "provider": item.platform,
            "type": item.service,
            "price": item.final_fare,
            "eta": item.description,
            "fare_type": "Estimated (not live)",
            "deep_link": item.deep_link,
        }
        for item in estimates
    ]
    links = {
        "Uber": uber_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon, pickup, drop),
        "Ola": ola_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon),
        "Rapido": rapido_deep_link(pickup_lat, pickup_lon, drop_lat, drop_lon),
    }
    distance_km = haversine_distance(pickup_lat, pickup_lon, drop_lat, drop_lon)
    return {
        "fares": fares,
        "live_links": links,
        "distance_km": round(distance_km, 1),
        "fare_type": "Estimated fares; live prices must be confirmed in the provider app.",
    }
