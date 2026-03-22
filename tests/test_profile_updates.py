"""
Unit tests for real-time profile update logic.
Uses mocked CacheService to test ProfileUpdater in isolation.
"""

import pytest
from unittest.mock import MagicMock, call
from app.services.profile_updater import ProfileUpdater
from app.services.cache_service import CacheService
from app.models.domain import UserProfile
from app.utils.constants import COLD_START_THRESHOLD


def make_mock_cache(
    existing_profile: dict | None = None,
    recent_clicks: list[int] | None = None,
) -> MagicMock:
    cache = MagicMock(spec=CacheService)
    cache.get_user_profile.return_value = existing_profile
    cache.get_recent_clicks.return_value = recent_clicks or []
    return cache


# ---------------------------------------------------------------------------
# ProfileUpdater.on_click
# ---------------------------------------------------------------------------

class TestOnClick:
    def test_pushes_click_to_cache(self):
        cache = make_mock_cache()
        ProfileUpdater(cache).on_click(user_id=1, item_id=5, item_genres="Action")
        cache.push_click.assert_called_once_with(1, 5)

    def test_invalidates_rec_cache(self):
        cache = make_mock_cache()
        ProfileUpdater(cache).on_click(user_id=1, item_id=5, item_genres="Drama")
        cache.invalidate_recs.assert_called_once_with(1)

    def test_increments_trending(self):
        cache = make_mock_cache()
        ProfileUpdater(cache).on_click(user_id=1, item_id=5, item_genres="Comedy")
        cache.increment_trending.assert_called_once_with(5)

    def test_initialises_blank_profile_for_new_user(self):
        cache = make_mock_cache(existing_profile=None)
        profile = ProfileUpdater(cache).on_click(
            user_id=999, item_id=3, item_genres="Action|Thriller"
        )
        assert profile.user_id == 999
        assert profile.total_interactions == 1
        assert "Action" in profile.genre_affinity or "Thriller" in profile.genre_affinity

    def test_increments_total_interactions_for_existing_user(self):
        existing = UserProfile(user_id=1, total_interactions=4).to_dict()
        cache = make_mock_cache(existing_profile=existing)
        profile = ProfileUpdater(cache).on_click(
            user_id=1, item_id=7, item_genres="Sci-Fi"
        )
        assert profile.total_interactions == 5

    def test_cold_start_flag_clears_at_threshold(self):
        """At exactly COLD_START_THRESHOLD interactions, is_cold_start becomes False."""
        existing = UserProfile(
            user_id=1,
            total_interactions=COLD_START_THRESHOLD - 1,
            is_cold_start=True,
        ).to_dict()
        cache = make_mock_cache(existing_profile=existing)
        profile = ProfileUpdater(cache).on_click(
            user_id=1, item_id=8, item_genres="Drama"
        )
        assert profile.total_interactions == COLD_START_THRESHOLD
        assert profile.is_cold_start is False

    def test_cold_start_flag_stays_true_below_threshold(self):
        existing = UserProfile(
            user_id=1, total_interactions=1, is_cold_start=True
        ).to_dict()
        cache = make_mock_cache(existing_profile=existing)
        profile = ProfileUpdater(cache).on_click(
            user_id=1, item_id=9, item_genres="Comedy"
        )
        assert profile.is_cold_start is True

    def test_genre_affinity_updates_on_click(self):
        cache = make_mock_cache(existing_profile=None)
        profile = ProfileUpdater(cache).on_click(
            user_id=1, item_id=1, item_genres="Action|Comedy"
        )
        assert "Action" in profile.genre_affinity
        assert "Comedy" in profile.genre_affinity
        assert profile.genre_affinity["Action"] > 0

    def test_genre_affinity_merges_across_clicks(self):
        """Second click should increase existing genre affinity, not reset it."""
        # First click: Action
        first_profile = UserProfile(
            user_id=1,
            total_interactions=1,
            genre_affinity={"Action": 0.15},
        ).to_dict()
        cache = make_mock_cache(existing_profile=first_profile, recent_clicks=[1])
        profile = ProfileUpdater(cache).on_click(
            user_id=1, item_id=2, item_genres="Action"
        )
        # Action affinity should grow (EMA update increases it)
        assert profile.genre_affinity.get("Action", 0) > 0.15

    def test_returns_userprofile_instance(self):
        cache = make_mock_cache()
        result = ProfileUpdater(cache).on_click(
            user_id=1, item_id=1, item_genres="Drama"
        )
        assert isinstance(result, UserProfile)

    def test_profile_is_persisted_to_cache(self):
        cache = make_mock_cache()
        ProfileUpdater(cache).on_click(user_id=1, item_id=1, item_genres="Horror")
        cache.set_user_profile.assert_called_once()
        # First arg is user_id
        assert cache.set_user_profile.call_args[0][0] == 1


# ---------------------------------------------------------------------------
# ProfileUpdater.get_or_init_profile
# ---------------------------------------------------------------------------

class TestGetOrInitProfile:
    def test_returns_existing_profile(self):
        existing = UserProfile(user_id=5, total_interactions=10).to_dict()
        cache = make_mock_cache(existing_profile=existing, recent_clicks=[3, 7])
        profile = ProfileUpdater(cache).get_or_init_profile(user_id=5)
        assert profile.user_id == 5
        assert profile.total_interactions == 10
        assert profile.recent_clicks == [3, 7]

    def test_returns_blank_profile_for_new_user(self):
        cache = make_mock_cache(existing_profile=None)
        profile = ProfileUpdater(cache).get_or_init_profile(user_id=9999)
        assert profile.user_id == 9999
        assert profile.total_interactions == 0
        assert profile.is_cold_start is True
        assert profile.recent_clicks == []

    def test_syncs_recent_clicks_from_redis_list(self):
        existing = UserProfile(user_id=2, recent_clicks=[1, 2]).to_dict()
        # Redis list has more up-to-date data
        cache = make_mock_cache(
            existing_profile=existing, recent_clicks=[9, 8, 7]
        )
        profile = ProfileUpdater(cache).get_or_init_profile(user_id=2)
        # Should reflect Redis list, not stale profile data
        assert profile.recent_clicks == [9, 8, 7]
