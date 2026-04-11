"""
app/core/cache/service.py — Cache helpers wrapping Flask-Caching.

Toggle between Redis and in-memory via CACHE_TYPE env var:
  CACHE_TYPE=redis   → Redis backend (needs REDIS_URL)
  CACHE_TYPE=simple  → In-process dictionary (no external deps)
"""

from app import cache


def get_cached(key):
    """Retrieve a value from the cache. Returns None on miss."""
    return cache.get(key)


def set_cached(key, value, timeout=300):
    """Store a value in the cache with an optional TTL (seconds)."""
    cache.set(key, value, timeout=timeout)


def delete_cached(key):
    """Invalidate a single cache key."""
    cache.delete(key)


def delete_by_prefix(prefix):
    """
    Best-effort bulk invalidation by key prefix.
    Works with Redis; no-op on in-memory backend.
    """
    try:
        cache.delete_many(*cache.cache._cache.keys())  # simple backend
    except AttributeError:
        # Redis backend: use scan + delete
        from flask import current_app
        import redis as redis_lib
        r = redis_lib.from_url(current_app.config.get("CACHE_REDIS_URL", "redis://localhost:6379/0"))
        for key in r.scan_iter(f"{prefix}*"):
            r.delete(key)


def flush_all():
    """Clear the entire cache (use sparingly)."""
    cache.clear()
