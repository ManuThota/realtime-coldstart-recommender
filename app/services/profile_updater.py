"""
Real-time user profile update service.

When a click event arrives:
1. Push the item to the user's Redis click list.
2. Load (or initialise) the user's profile from Redis.
3. Update the genre affinity vector with the clicked item's genres.
4. Persist the updated profile back to Redis.
5. Invalidate the cached recommendation list so the next request recomputes.

This is the core of the "real-time" promise: no retraining, just state updates.
"""

from app.core.logging import get_logger
from app.models.domain import UserProfile
from app.services.cache_service import CacheService
from app.utils.helpers import genres_to_vector, merge_genre_affinities
from app.utils.constants import COLD_START_THRESHOLD

logger = get_logger(__name__)


class ProfileUpdater:
    def __init__(self, cache: CacheService):
        self.cache = cache

    def on_click(self, user_id: int, item_id: int, item_genres: str) -> UserProfile:
        """
        Called when a click event is received.
        Returns the updated UserProfile.
        """
        # 1. Push click to the list (also updates Redis EXPIRE)
        self.cache.push_click(user_id, item_id)

        # 2. Load or initialise the profile
        raw = self.cache.get_user_profile(user_id)
        if raw:
            profile = UserProfile.from_dict(raw)
        else:
            profile = UserProfile(user_id=user_id)

        # 3. Update recent_clicks list in the profile object
        recent = self.cache.get_recent_clicks(user_id, limit=50)
        profile.recent_clicks = recent
        profile.total_interactions += 1

        # 4. Update cold-start flag
        if profile.total_interactions >= COLD_START_THRESHOLD:
            profile.is_cold_start = False

        # 5. Update genre affinity
        genre_signal = genres_to_vector(item_genres)
        profile.genre_affinity = merge_genre_affinities(
            profile.genre_affinity, genre_signal, decay=0.15
        )

        # 6. Persist
        self.cache.set_user_profile(user_id, profile.to_dict())

        # 7. Invalidate stale recommendation cache
        self.cache.invalidate_recs(user_id)

        # 8. Increment the item's trending score
        self.cache.increment_trending(item_id)

        logger.info(
            "Profile updated: user=%d item=%d interactions=%d cold_start=%s",
            user_id, item_id, profile.total_interactions, profile.is_cold_start,
        )
        return profile

    def get_or_init_profile(self, user_id: int) -> UserProfile:
        """Load an existing profile or return a blank cold-start one."""
        raw = self.cache.get_user_profile(user_id)
        if raw:
            profile = UserProfile.from_dict(raw)
            # Sync recent clicks from the authoritative Redis list
            profile.recent_clicks = self.cache.get_recent_clicks(user_id, limit=50)
            return profile

        # New user — empty profile
        return UserProfile(user_id=user_id)
