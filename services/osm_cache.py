
import json
import sqlite3
import time

from pathlib import Path
from typing import Any


# Store the database inside the project.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / "data"
DB_PATH = CACHE_DIR / "osm_cache.db"

# Fresh cache lifetime: 24 hours.
CACHE_TTL_SECONDS = 24 * 60 * 60


def get_connection():
    """Create a SQLite database connection."""

    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DB_PATH,
        timeout=15
    )

    connection.row_factory = sqlite3.Row

    return connection


def initialize_cache():
    """Create the cache table if it does not exist."""

    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS osm_cache (
                cache_key TEXT PRIMARY KEY,
                data_json TEXT NOT NULL,
                fetched_at REAL NOT NULL
            )
        """)

        connection.commit()


def build_cache_key(
    service: str,
    latitude: float,
    longitude: float,
    radius_km: int
) -> str:
    """Build a consistent cache key for a location search."""

    if not service or not service.strip():
        raise ValueError("Service name is required.")

    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude.")

    if not 1 <= radius_km <= 100:
        raise ValueError("Radius must be between 1 and 100 km.")

    return (
        f"{service.strip().lower()}:"
        f"{latitude:.4f}:"
        f"{longitude:.4f}:"
        f"{radius_km}"
    )


def save_cache(cache_key: str, data: Any) -> None:
    """Save successful search results to SQLite."""

    if not cache_key:
        raise ValueError("Cache key is required.")

    if data is None:
        raise ValueError("Cannot cache empty data.")

    data_json = json.dumps(
        data,
        ensure_ascii=False
    )

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO osm_cache (
                cache_key,
                data_json,
                fetched_at
            )
            VALUES (?, ?, ?)

            ON CONFLICT(cache_key)
            DO UPDATE SET
                data_json = excluded.data_json,
                fetched_at = excluded.fetched_at
        """, (
            cache_key,
            data_json,
            time.time()
        ))

        connection.commit()


def get_cache(
    cache_key: str,
    allow_stale: bool = False
) -> dict | None:
    """
    Retrieve cached results.

    Fresh results are returned by default.
    Expired results are returned only when allow_stale=True.
    """

    if not cache_key:
        raise ValueError("Cache key is required.")

    with get_connection() as connection:
        row = connection.execute("""
            SELECT data_json, fetched_at
            FROM osm_cache
            WHERE cache_key = ?
        """, (cache_key,)).fetchone()

    if row is None:
        return None

    fetched_at = row["fetched_at"]
    age_seconds = max(0, time.time() - fetched_at)

    is_stale = age_seconds > CACHE_TTL_SECONDS

    if is_stale and not allow_stale:
        return None

    return {
        "data": json.loads(row["data_json"]),
        "fetched_at": fetched_at,
        "age_seconds": round(age_seconds, 2),
        "is_stale": is_stale
    }


def delete_cache(cache_key: str) -> bool:
    """Delete a particular cache entry."""

    with get_connection() as connection:
        cursor = connection.execute("""
            DELETE FROM osm_cache
            WHERE cache_key = ?
        """, (cache_key,))

        connection.commit()

        return cursor.rowcount > 0


def clear_cache() -> None:
    """Clear all saved OSM cache entries."""

    with get_connection() as connection:
        connection.execute("DELETE FROM osm_cache")
        connection.commit()


# Initialize database when this module is imported.
initialize_cache()
