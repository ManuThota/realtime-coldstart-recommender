"""
Redis client singleton.
Provides a shared async-compatible Redis connection pool.

Key naming conventions used throughout the app:
  user:profile:{user_id}         - lightweight user taste vector (JSON)
  user:clicks:{user_id}          - recent click history (Redis list, capped at 50)
  recs:cache:{user_id}           - cached recommendation list (JSON)
  trending:global                - global trending item scores (sorted set)
  item:meta:{item_id}            - item metadata cache (JSON)
"""

import redis
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
_redis_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """Return the shared Redis client, initialising it on first call."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,  # Always work with str, not bytes
            socket_connect_timeout=5,
            socket_timeout=5,
        )
        logger.info("Redis client initialised: %s", settings.REDIS_URL)
    return _redis_client


def close_redis() -> None:
    global _redis_client
    if _redis_client:
        _redis_client.close()
        _redis_client = None
        logger.info("Redis connection closed.")
