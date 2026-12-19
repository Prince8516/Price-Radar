"""
vehicle_fare.py  —  Price Radar | Vehicle & Cab Fare Estimation Engine
=======================================================================
Provides:
  • haversine_distance()         — GPS → road-adjusted kilometres
  • FARE_RATES                   — baseline rate config for all services
  • PRESET_LOCATIONS             — popular Indian city landmark coordinates
  • calculate_vehicle_fares()    — full fare list, sorted cheapest-first
  • log_fare_estimate()          — persist a fare quote to ride_fare_log
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional


# ─────────────────────────────────────────────────────────────────────────────
# Preset locations  (city → landmark → (lat, lon))
# ─────────────────────────────────────────────────────────────────────────────
PRESET_LOCATIONS: dict[str, dict[str, tuple[float, float]]] = {
    "Mumbai": {
        "Chhatrapati Shivaji Maharaj Terminus (CST)": (18.9398, 72.8355),
        "Bandra Kurla Complex (BKC)":                 (19.0596, 72.8656),
        "Mumbai International Airport (T2)":           (19.0896, 72.8656),
        "Dadar Railway Station":                       (19.0178, 72.8478),
        "Navi Mumbai (Vashi)":                         (19.0771, 73.0000),
        "Andheri West":                                (19.1197, 72.8464),
        "Powai (Hiranandani)":                         (19.1177, 72.9065),
        "Lower Parel":                                 (18.9949, 72.8337),
        "Thane Station":                               (19.1830, 72.9760),
        "Borivali East":                               (19.2295, 72.8567),
    },
    "Delhi": {
        "Indira Gandhi International Airport":         (28.5562, 77.1000),
        "Connaught Place":                             (28.6315, 77.2167),
        "New Delhi Railway Station":                   (28.6431, 77.2194),
        "Gurgaon Cyber City":                          (28.4944, 77.0878),
        "Noida Sector 18":                             (28.5706, 77.3219),
        "Lajpat Nagar":                                (28.5653, 77.2433),
        "South Extension":                             (28.5733, 77.2139),
        "Saket Mall":                                  (28.5244, 77.2066),
    },
    "Bangalore": {
        "Kempegowda International Airport":            (13.1986, 77.7066),
        "Majestic (KSR) Bus Stand":                    (12.9767, 77.5713),
        "Indiranagar 100 Feet Road":                   (12.9719, 77.6412),
        "Koramangala 5th Block":                       (12.9352, 77.6245),
        "Whitefield (ITPL)":                           (12.9698, 77.7500),
        "Electronic City Phase 1":                     (12.8399, 77.6770),
        "MG Road":                                     (12.9757, 77.6108),
        "HSR Layout":                                  (12.9116, 77.6389),
    },
    "Pune": {
        "Pune Airport":                                (18.5793, 73.9089),
        "Pune Railway Station":                        (18.5285, 73.8741),
        "Hinjewadi IT Park":                           (18.5904, 73.7380),
        "Magarpatta City":                             (18.5089, 73.9260),
        "Baner Road":                                  (18.5590, 73.7868),
        "Kothrud":                                     (18.5074, 73.8078),
    },
    "Hyderabad": {
        "Rajiv Gandhi International Airport":          (17.2403, 78.4294),
        "Hitech City":                                 (17.4432, 78.3773),
        "Charminar":                                   (17.3616, 78.4747),
        "Secunderabad Railway Station":                (17.4399, 78.4983),
        "Gachibowli":                                  (17.4401, 78.3489),
        "Jubilee Hills":                               (17.4316, 78.4071),
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# Fare rate config
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class FareRate:
    """Baseline fare structure for one vehicle service."""
    platform:   str           # e.g. "Ola"
    service:    str           # e.g. "Ola Mini"
    icon:       str           # emoji icon
    base_fare:  float         # flat flag-fall charge (₹)
    per_km:     float         # per-kilometre rate (₹)
    per_min:    float         # per-minute waiting/traffic rate (₹)
    min_fare:   float         # minimum billable fare (₹)
    color:      str           # hex colour for UI cards
    bg_color:   str           # rgba background for UI cards
    description: str = ""     # short service description


# All rates are representative of Indian metro averages (2024 data)
FARE_RATES: list[FareRate] = [
    # ── Auto Rickshaw ──────────────────────────────────────────────────────
    FareRate(
        platform="Auto Rickshaw",
        service="Auto Rickshaw",
        icon="🛺",
        base_fare=25.0,
        per_km=14.0,
        per_min=0.75,
        min_fare=30.0,
        color="#F59E0B",
        bg_color="rgba(245,158,11,0.10)",
        description="Metered · No AC · Fastest for short hops",
    ),
    # ── Rapido ─────────────────────────────────────────────────────────────
    FareRate(
        platform="Rapido",
        service="Rapido Bike",
        icon="🏍️",
        base_fare=15.0,
        per_km=7.0,
        per_min=0.50,
        min_fare=20.0,
        color="#6EE7B7",
        bg_color="rgba(110,231,183,0.10)",
        description="Bike taxi · Beat traffic · Solo rider",
    ),
    FareRate(
        platform="Rapido",
        service="Rapido Auto",
        icon="🛺",
        base_fare=20.0,
        per_km=12.0,
        per_min=0.60,
        min_fare=25.0,
        color="#6EE7B7",
        bg_color="rgba(110,231,183,0.10)",
        description="Rapido auto · App-based metering",
    ),
    # ── Ola ────────────────────────────────────────────────────────────────
    FareRate(
        platform="Ola",
        service="Ola Mini",
        icon="🚕",
        base_fare=40.0,
        per_km=11.0,
        per_min=1.00,
        min_fare=60.0,
        color="#48CAE4",
        bg_color="rgba(72,202,228,0.10)",
        description="Hatchback · AC · Up to 4 passengers",
    ),
    FareRate(
        platform="Ola",
        service="Ola Sedan",
        icon="🚗",
        base_fare=55.0,
        per_km=14.0,
        per_min=1.25,
        min_fare=80.0,
        color="#48CAE4",
        bg_color="rgba(72,202,228,0.10)",
        description="Sedan · AC · Comfortable ride",
    ),
    FareRate(
        platform="Ola",
        service="Ola Prime",
        icon="🚙",
        base_fare=75.0,
        per_km=18.0,
        per_min=1.50,
        min_fare=100.0,
        color="#48CAE4",
        bg_color="rgba(72,202,228,0.10)",
        description="Premium SUV · Top-rated drivers · Extra comfort",
    ),
    # ── Uber ───────────────────────────────────────────────────────────────
    FareRate(
        platform="Uber",
        service="Uber Go",
        icon="🚕",
        base_fare=40.0,
        per_km=12.0,
        per_min=1.00,
        min_fare=65.0,
        color="#A78BFA",
        bg_color="rgba(167,139,250,0.10)",
        description="Hatchback · AC · Everyday rides",
    ),
    FareRate(
        platform="Uber",
        service="Uber Go Sedan",
        icon="🚗",
        base_fare=55.0,
        per_km=15.0,
        per_min=1.25,
        min_fare=85.0,
        color="#A78BFA",
        bg_color="rgba(167,139,250,0.10)",
        description="Sedan · AC · More legroom",
    ),
    FareRate(
        platform="Uber",
        service="Uber Premier",
        icon="🚙",
        base_fare=80.0,
        per_km=20.0,
        per_min=1.75,
        min_fare=110.0,
        color="#A78BFA",
        bg_color="rgba(167,139,250,0.10)",
        description="Premium vehicles · Professional drivers",
    ),
    FareRate(
        platform="Uber",
        service="Uber XL",
        icon="🚐",
        base_fare=90.0,
        per_km=22.0,
        per_min=2.00,
        min_fare=120.0,
        color="#A78BFA",
        bg_color="rgba(167,139,250,0.10)",
        description="SUV / MPV · Up to 6 passengers · Group rides",
    ),
]

# Lookup dict for quick access by service name
FARE_RATES_BY_SERVICE: dict[str, FareRate] = {r.service: r for r in FARE_RATES}


# ─────────────────────────────────────────────────────────────────────────────
# Haversine distance
# ─────────────────────────────────────────────────────────────────────────────
_EARTH_RADIUS_KM = 6371.0


def haversine_distance(
    lat1: float, lon1: float,
    lat2: float, lon2: float,
) -> float:
    """
    Estimate road distance in kilometres from two GPS coordinates.

    Applies a 1.25 road-factor multiplier to the Haversine straight-line
    distance as a practical estimate for intra-city ride pricing.

    Parameters
    ----------
    lat1, lon1 : float  — pickup  latitude / longitude (decimal degrees)
    lat2, lon2 : float  — dropoff latitude / longitude (decimal degrees)

    Returns
    -------
    float : road-adjusted distance in kilometres, rounded to 2 decimal places
    """
    # Convert degrees → radians
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δφ      = math.radians(lat2 - lat1)
    Δλ      = math.radians(lon2 - lon1)

    # Haversine formula
    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return round(_EARTH_RADIUS_KM * c * 1.25, 2)


# ─────────────────────────────────────────────────────────────────────────────
# Fare result dataclass
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class FareEstimate:
    platform:          str
    service:           str
    icon:              str
    distance_km:       float
    base_fare:         float
    distance_cost:     float
    surge_multiplier:  float
    final_fare:        float
    min_fare:          float
    color:             str
    bg_color:          str
    description:       str
    is_cheapest:       bool = False
    is_costliest:      bool = False

    def to_dict(self) -> dict:
        return asdict(self)


# ─────────────────────────────────────────────────────────────────────────────
# Core fare calculation
# ─────────────────────────────────────────────────────────────────────────────
def calculate_vehicle_fares(
    distance_km:       float,
    surge_multiplier:  float = 1.0,
    avg_speed_kmh:     float = 25.0,   # used for per-minute waiting estimate
    services:          Optional[list[str]] = None,
) -> list[FareEstimate]:
    """
    Calculate fare estimates for all (or selected) vehicle services.

    Parameters
    ----------
    distance_km       : trip distance in kilometres (from haversine_distance)
    surge_multiplier  : demand-based pricing multiplier (1.0 = no surge)
    avg_speed_kmh     : assumed average speed for per-minute cost component
    services          : optional whitelist of service names to include;
                        None = include all services

    Returns
    -------
    list[FareEstimate] sorted cheapest → costliest, with is_cheapest /
    is_costliest flags set on the respective entries.
    """
    if distance_km <= 0:
        raise ValueError(f"distance_km must be positive, got {distance_km}")
    if not (1.0 <= surge_multiplier <= 5.0):
        raise ValueError(f"surge_multiplier must be in [1.0, 5.0], got {surge_multiplier}")

    rates = FARE_RATES if services is None else [
        r for r in FARE_RATES if r.service in services
    ]

    # Estimated trip time in minutes (used for per-minute cost component)
    trip_minutes = (distance_km / avg_speed_kmh) * 60.0

    estimates: list[FareEstimate] = []
    for rate in rates:
        distance_cost = rate.per_km * distance_km
        time_cost     = rate.per_min * trip_minutes
        raw_fare      = rate.base_fare + distance_cost + time_cost
        # Apply surge only to variable components (standard industry practice)
        surge_fare    = rate.base_fare + (distance_cost + time_cost) * surge_multiplier
        final_fare    = round(max(surge_fare, rate.min_fare), 2)

        estimates.append(FareEstimate(
            platform         = rate.platform,
            service          = rate.service,
            icon             = rate.icon,
            distance_km      = distance_km,
            base_fare        = rate.base_fare,
            distance_cost    = round(distance_cost, 2),
            surge_multiplier = surge_multiplier,
            final_fare       = final_fare,
            min_fare         = rate.min_fare,
            color            = rate.color,
            bg_color         = rate.bg_color,
            description      = rate.description,
        ))

    # Sort cheapest → costliest
    estimates.sort(key=lambda e: e.final_fare)

    # Tag extremes (guard: empty list)
    if estimates:
        estimates[0].is_cheapest  = True
        estimates[-1].is_costliest = True

    return estimates


# ─────────────────────────────────────────────────────────────────────────────
# Helper — flat list of all city+landmark names for select boxes
# ─────────────────────────────────────────────────────────────────────────────
def get_location_options() -> dict[str, tuple[float, float]]:
    """
    Returns a flat {display_label: (lat, lon)} dict for use in
    st.selectbox() — labels are formatted as "City — Landmark".
    """
    options: dict[str, tuple[float, float]] = {}
    for city, landmarks in PRESET_LOCATIONS.items():
        for landmark, coords in landmarks.items():
            label = f"{city} — {landmark}"
            options[label] = coords
    return options


# ─────────────────────────────────────────────────────────────────────────────
# Helper — summary stats from a fare list
# ─────────────────────────────────────────────────────────────────────────────
def fare_summary(estimates: list[FareEstimate]) -> dict:
    """Return cheapest, costliest, average, and potential savings."""
    if not estimates:
        return {}
    fares = [e.final_fare for e in estimates]
    return {
        "cheapest":      estimates[0],
        "costliest":     estimates[-1],
        "avg_fare":      round(sum(fares) / len(fares), 2),
        "savings":       round(estimates[-1].final_fare - estimates[0].final_fare, 2),
        "savings_pct":   round(
            (estimates[-1].final_fare - estimates[0].final_fare)
            / estimates[-1].final_fare * 100, 1
        ),
        "total_options": len(estimates),
    }
