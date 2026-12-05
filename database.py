"""Small optional SQLite cache. Database failures never block analysis."""

import json
import logging
import os
import sqlite3
import time

logger = logging.getLogger(__name__)


def _connect(database_path):
    directory = os.path.dirname(os.path.abspath(database_path))
    os.makedirs(directory, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=3)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS repository_cache (
            cache_key TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            cached_at REAL NOT NULL
        )
        """
    )
    return connection


def get_cached_analysis(cache_key, database_path, ttl_seconds):
    try:
        with _connect(database_path) as connection:
            row = connection.execute(
                "SELECT payload, cached_at FROM repository_cache WHERE cache_key = ?",
                (cache_key,),
            ).fetchone()
        if row is None or time.time() - row[1] > ttl_seconds:
            return None
        payload = json.loads(row[0])
        return payload if isinstance(payload, dict) else None
    except (OSError, sqlite3.Error, ValueError, TypeError) as error:
        logger.warning("Repository cache read failed: %s", error.__class__.__name__)
        return None


def set_cached_analysis(cache_key, analysis, database_path):
    try:
        payload = json.dumps(analysis)
        with _connect(database_path) as connection:
            connection.execute(
                """
                INSERT INTO repository_cache (cache_key, payload, cached_at)
                VALUES (?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload = excluded.payload,
                    cached_at = excluded.cached_at
                """,
                (cache_key, payload, time.time()),
            )
    except (OSError, sqlite3.Error, ValueError, TypeError) as error:
        logger.warning("Repository cache write failed: %s", error.__class__.__name__)


def clear_expired_cache(database_path, ttl_seconds):
    """Remove expired cache entries; useful for maintenance and tests."""
    try:
        with _connect(database_path) as connection:
            connection.execute(
                "DELETE FROM repository_cache WHERE cached_at < ?",
                (time.time() - ttl_seconds,),
            )
    except (OSError, sqlite3.Error) as error:
        logger.warning("Repository cache cleanup failed: %s", error.__class__.__name__)
