"""PriceRadar SQLite persistence layer compatible with main_2.py.

Keeps the legacy product/fare helpers and exposes the save_* names expected
by the current Streamlit UI. Existing price_tracker.db data is preserved.
"""
from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any

DB_PATH = Path(__file__).with_name("price_tracker.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS price_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL, platform TEXT NOT NULL, title TEXT NOT NULL,
            price REAL NOT NULL, url TEXT, image_url TEXT, rating REAL,
            in_stock INTEGER DEFAULT 1, scraped_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_price_log_query ON price_log(query, scraped_at);
        CREATE TABLE IF NOT EXISTS grocery_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL, platform TEXT NOT NULL, title TEXT NOT NULL,
            price REAL NOT NULL, url TEXT, image_url TEXT, scraped_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_grocery_log_query ON grocery_log(query, scraped_at);
        CREATE TABLE IF NOT EXISTS ride_fare_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pickup TEXT NOT NULL, drop_loc TEXT NOT NULL,
            platform TEXT NOT NULL, service TEXT NOT NULL,
            fare REAL NOT NULL, scraped_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_fare_log_route ON ride_fare_log(pickup, drop_loc, scraped_at);
        """)


def _rows(results: Any) -> list[dict]:
    if results is None: return []
    if isinstance(results, dict):
        for key in ("results", "products", "fares", "data"):
            if isinstance(results.get(key), list): return results[key]
        return [results]
    return list(results) if isinstance(results, (list, tuple)) else []


def _price(item: dict) -> float | None:
    raw = item.get("price", item.get("fare", item.get("final_fare", item.get("estimated_fare"))))
    try:
        value = float(str(raw).replace("₹", "").replace(",", "").strip())
        return value if value > 0 else None
    except (TypeError, ValueError): return None


def _save_products(table: str, query: str, results: Any) -> int:
    now = datetime.utcnow().isoformat(timespec="seconds")
    records = []
    for item in _rows(results):
        if not isinstance(item, dict): continue
        price = _price(item)
        if price is None: continue
        title = str(item.get("title") or item.get("name") or query)
        platform = str(item.get("platform") or item.get("source") or item.get("store") or "Store")
        url = str(item.get("url") or item.get("link") or "")
        image = str(item.get("image_url") or item.get("image") or item.get("thumbnail") or "")
        if table == "price_log":
            try: rating = float(item.get("rating")) if item.get("rating") not in (None, "") else None
            except (TypeError, ValueError): rating = None
            records.append((query.lower().strip(), platform, title, price, url, image, rating, int(item.get("in_stock", 1)), now))
        else:
            records.append((query.lower().strip(), platform, title, price, url, image, now))
    if not records: return 0
    with get_connection() as conn:
        if table == "price_log":
            conn.executemany("INSERT INTO price_log(query,platform,title,price,url,image_url,rating,in_stock,scraped_at) VALUES(?,?,?,?,?,?,?,?,?)", records)
        else:
            conn.executemany("INSERT INTO grocery_log(query,platform,title,price,url,image_url,scraped_at) VALUES(?,?,?,?,?,?,?)", records)
    return len(records)


def save_ecommerce_prices(query: str, results: Any) -> int:
    return _save_products("price_log", query, results)


def save_grocery_prices(query: str, results: Any) -> int:
    return _save_products("grocery_log", query, results)


def log_prices(query: str, results: Any) -> int:
    return save_ecommerce_prices(query, results)


def save_cab_fares(pickup: str, drop_loc: str, results: Any) -> int:
    now = datetime.utcnow().isoformat(timespec="seconds")
    records = []
    for item in _rows(results):
        if not isinstance(item, dict): continue
        fare = _price(item)
        if fare is None: continue
        platform = str(item.get("platform") or item.get("provider") or "Cab")
        service = str(item.get("service") or item.get("type") or item.get("vehicle") or "Standard")
        records.append((pickup, drop_loc, platform, service, fare, now))
    if not records: return 0
    with get_connection() as conn:
        conn.executemany("INSERT INTO ride_fare_log(pickup,drop_loc,platform,service,fare,scraped_at) VALUES(?,?,?,?,?,?)", records)
    return len(records)


def log_fare_estimate(pickup: str, drop_loc: str, distance_km: float, estimates: Any, **kwargs) -> int:
    # Compatibility with the older fare logger's object/dict format.
    mapped = []
    for e in _rows(estimates):
        if isinstance(e, dict): mapped.append(e)
        else:
            mapped.append({"platform": getattr(e, "platform", "Cab"), "service": getattr(e, "service", "Standard"), "final_fare": getattr(e, "final_fare", None)})
    return save_cab_fares(pickup, drop_loc, mapped)


def get_price_history(query: str, days: int = 30):
    import pandas as pd
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
    with get_connection() as conn:
        rows = conn.execute("SELECT price, scraped_at AS recorded_at, platform, title FROM price_log WHERE query=? AND scraped_at>=? ORDER BY scraped_at", (query.lower().strip(), cutoff)).fetchall()
    return pd.DataFrame([dict(r) for r in rows], columns=["price", "recorded_at", "platform", "title"])


def get_grocery_history(query: str, days: int = 30):
    import pandas as pd
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
    with get_connection() as conn:
        rows = conn.execute("SELECT price, scraped_at AS recorded_at, platform, title FROM grocery_log WHERE query=? AND scraped_at>=? ORDER BY scraped_at", (query.lower().strip(), cutoff)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])


def get_fare_history(pickup: str | None = None, drop_loc: str | None = None, days: int = 30):
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
    clauses, params = ["scraped_at>=?"], [cutoff]
    if pickup: clauses.append("pickup=?"); params.append(pickup)
    if drop_loc: clauses.append("drop_loc=?"); params.append(drop_loc)
    with get_connection() as conn:
        rows = conn.execute("SELECT pickup,drop_loc,platform,service,fare,scraped_at FROM ride_fare_log WHERE " + " AND ".join(clauses) + " ORDER BY scraped_at", params).fetchall()
    return [dict(r) for r in rows]


def get_db_stats() -> dict:
    with get_connection() as conn:
        e = conn.execute("SELECT COUNT(*) FROM price_log").fetchone()[0]
        g = conn.execute("SELECT COUNT(*) FROM grocery_log").fetchone()[0]
        c = conn.execute("SELECT COUNT(*) FROM ride_fare_log").fetchone()[0]
    return {"ecommerce_records": e, "grocery_records": g, "cab_records": c}


def get_latest_prices(query: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT platform,title,price,url,image_url,rating,in_stock,scraped_at FROM price_log WHERE id IN (SELECT MAX(id) FROM price_log WHERE query=? GROUP BY platform) ORDER BY price", (query.lower().strip(),)).fetchall()
    return [dict(r) for r in rows]


def list_tracked_queries() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute("SELECT DISTINCT query FROM price_log ORDER BY query").fetchall()
    return [r[0] for r in rows]


def delete_query(query: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM price_log WHERE query=?", (query.lower().strip(),))


init_db()
