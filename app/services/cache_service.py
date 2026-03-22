"""
Thin wrapper around Redis for structured data access.
All Redis key construction and TTL management lives here.
"""

import json
from typing import Optional
from redis import Redis
from app.core.config import get_settings
from app.core.logging import get_logger
from app.utils.constants import (
    REDIS_USER_PROFILE,
    REDIS_USER_CLICKS,
    REDIS_REC_CACHE,
    REDIS_TRENDING,
    REDIS_ITEM_META,
    MAX_RECENT_CLICKS,
)
from app.utils.helpers import safe_json_loads

logger = get_logger(__name__)
settings = get_settings()


class CacheService:
    def __init__(self, redis_client: Redis):
        self.r = redis_client

    # ------------------------------------------------------------------
    # User profile
    # ------------------------------------------------------------------

    def get_user_profile(self, user_id: int) -> Optional[dict]:
        key = REDIS_USER_PROFILE.format(user_id=user_id)
        return safe_json_loads(self.r.get(key))

    def set_user_profile(self, user_id: int, profile: dict) -> None:
        key = REDIS_USER_PROFILE.format(user_id=user_id)
        self.r.setex(key, settings.SESSION_TTL_SECONDS, json.dumps(profile))

    # ------------------------------------------------------------------
    # Recent click list  (Redis List, capped)
    # ------------------------------------------------------------------

    def push_click(self, user_id: int, item_id: int) -> None:
        key = REDIS_USER_CLICKS.format(user_id=user_id)
        pipe = self.r.pipeline()
        pipe.lpush(key, item_id)           # Push to front
        pipe.ltrim(key, 0, MAX_RECENT_CLICKS - 1)  # Keep last N
        pipe.expire(key, settings.SESSION_TTL_SECONDS)
        pipe.execute()

    def get_recent_clicks(self, user_id: int, limit: int = 10) -> list[int]:
        key = REDIS_USER_CLICKS.format(user_id=user_id)
        values = self.r.lrange(key, 0, limit - 1)
        return [int(v) for v in values]

    # ------------------------------------------------------------------
    # Recommendation cache
    # ------------------------------------------------------------------

    def get_cached_recs(self, user_id: int) -> Optional[list]:
        key = REDIS_REC_CACHE.format(user_id=user_id)
        return safe_json_loads(self.r.get(key))

    def set_cached_recs(self, user_id: int, recs: list) -> None:
        key = REDIS_REC_CACHE.format(user_id=user_id)
        self.r.setex(key, settings.CACHE_TTL_SECONDS, json.dumps(recs))

    def invalidate_recs(self, user_id: int) -> None:
        """Call this after a click event so the next request recomputes."""
        key = REDIS_REC_CACHE.format(user_id=user_id)
        self.r.delete(key)

    # ------------------------------------------------------------------
    # Trending (sorted set: item_id -> click_count)
    # ------------------------------------------------------------------

    def increment_trending(self, item_id: int, increment: float = 1.0) -> None:
        self.r.zincrby(REDIS_TRENDING, increment, item_id)

    def get_trending_ids(self, limit: int = 20) -> list[int]:
        items = self.r.zrevrange(REDIS_TRENDING, 0, limit - 1)
        return [int(i) for i in items]

    # ------------------------------------------------------------------
    # Item metadata cache
    # ------------------------------------------------------------------

    def get_item_meta(self, item_id: int) -> Optional[dict]:
        key = REDIS_ITEM_META.format(item_id=item_id)
        return safe_json_loads(self.r.get(key))

    def set_item_meta(self, item_id: int, meta: dict) -> None:
        key = REDIS_ITEM_META.format(item_id=item_id)
        self.r.set(key, json.dumps(meta))  # No TTL – item metadata is stable

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    def ping(self) -> bool:
        try:
            return self.r.ping()
        except Exception:
            return False
