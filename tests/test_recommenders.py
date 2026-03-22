"""
Unit tests for the recommendation service layer.
No DB or Redis required — pure in-memory tests.
"""

import pytest
from app.services.content_recommender import ContentRecommender
from app.services.collaborative_recommender import CollaborativeRecommender
from app.services.hybrid_recommender import HybridRecommender
from app.models.domain import UserProfile


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

SAMPLE_ITEMS = [
    {"id": 1, "title": "Action Movie",    "genres": "Action|Thriller", "tags": "guns explosions", "overview": "Lots of action and guns"},
    {"id": 2, "title": "Comedy Film",     "genres": "Comedy",          "tags": "funny humor",     "overview": "Very funny and lighthearted"},
    {"id": 3, "title": "Sci-Fi Drama",    "genres": "Sci-Fi|Drama",    "tags": "space future",    "overview": "Exploring the future of space"},
    {"id": 4, "title": "Horror Night",    "genres": "Horror|Thriller", "tags": "scary monsters",  "overview": "Terrifying monsters in the night"},
    {"id": 5, "title": "Romantic Story",  "genres": "Romance|Drama",   "tags": "love heartbreak", "overview": "A tender love story"},
]

SAMPLE_INTERACTIONS = [
    {"user_id": 1, "item_id": 1, "weight": 1.0},
    {"user_id": 1, "item_id": 3, "weight": 1.0},
    {"user_id": 2, "item_id": 2, "weight": 1.0},
    {"user_id": 2, "item_id": 5, "weight": 1.0},
    {"user_id": 3, "item_id": 1, "weight": 1.0},
    {"user_id": 3, "item_id": 4, "weight": 1.0},
]


@pytest.fixture
def fitted_content_rec():
    rec = ContentRecommender()
    rec.fit(SAMPLE_ITEMS)
    return rec


@pytest.fixture
def fitted_collab_rec():
    from app.services.collaborative_recommender import LIGHTFM_AVAILABLE
    if not LIGHTFM_AVAILABLE:
        pytest.skip("LightFM not installed — skipping collaborative tests")
    rec = CollaborativeRecommender(n_components=5, epochs=5)
    rec.fit(SAMPLE_INTERACTIONS)
    return rec


@pytest.fixture
def hybrid(fitted_content_rec, fitted_collab_rec):
    item_lookup = {i["id"]: i for i in SAMPLE_ITEMS}
    popularity = {i["id"]: float(i["id"]) / 5.0 for i in SAMPLE_ITEMS}
    return HybridRecommender(
        content_rec=fitted_content_rec,
        collab_rec=fitted_collab_rec,
        item_lookup=item_lookup,
        popularity_scores=popularity,
    )


# ---------------------------------------------------------------------------
# ContentRecommender tests
# ---------------------------------------------------------------------------

class TestContentRecommender:
    def test_fit_sets_fitted_flag(self, fitted_content_rec):
        assert fitted_content_rec._fitted is True

    def test_returns_correct_type(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([1], top_k=3)
        assert isinstance(result, dict)

    def test_does_not_recommend_liked_item(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([1])
        assert 1 not in result

    def test_respects_top_k(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([1], top_k=2)
        assert len(result) <= 2

    def test_scores_are_floats_between_0_and_1(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([1, 3])
        for score in result.values():
            assert 0.0 <= score <= 1.0

    def test_excludes_ids(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([1], exclude_ids={2, 3})
        assert 2 not in result
        assert 3 not in result

    def test_empty_liked_list_returns_empty(self, fitted_content_rec):
        result = fitted_content_rec.get_similar_items([])
        assert result == {}

    def test_unfitted_returns_empty(self):
        rec = ContentRecommender()
        result = rec.get_similar_items([1])
        assert result == {}

    def test_fit_with_empty_list(self):
        rec = ContentRecommender()
        rec.fit([])  # Should not raise
        assert not rec._fitted

    def test_action_similar_to_thriller(self, fitted_content_rec):
        """Action item 1 should rank Horror/Thriller (item 4) higher than Romance (item 5)."""
        result = fitted_content_rec.get_similar_items([1])
        ids_by_rank = sorted(result, key=result.get, reverse=True)
        # Thriller item (4) should appear before Romance item (5)
        if 4 in ids_by_rank and 5 in ids_by_rank:
            assert ids_by_rank.index(4) < ids_by_rank.index(5)


# ---------------------------------------------------------------------------
# CollaborativeRecommender tests
# ---------------------------------------------------------------------------

class TestCollaborativeRecommender:
    def test_fit_sets_ready(self, fitted_collab_rec):
        assert fitted_collab_rec.is_ready is True

    def test_known_user_gets_recs(self, fitted_collab_rec):
        result = fitted_collab_rec.get_recommendations(user_id=1, top_k=3)
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_unknown_user_returns_empty(self, fitted_collab_rec):
        result = fitted_collab_rec.get_recommendations(user_id=9999)
        assert result == {}

    def test_excludes_specified_ids(self, fitted_collab_rec):
        result = fitted_collab_rec.get_recommendations(
            user_id=1, top_k=5, exclude_ids={1, 2}
        )
        assert 1 not in result
        assert 2 not in result

    def test_unfitted_returns_empty(self):
        rec = CollaborativeRecommender()
        assert not rec.is_ready
        assert rec.get_recommendations(1) == {}


# ---------------------------------------------------------------------------
# HybridRecommender tests
# ---------------------------------------------------------------------------

class TestHybridRecommender:
    def test_cold_start_user_gets_popularity_fallback(self, hybrid):
        profile = UserProfile(user_id=9999, is_cold_start=True)
        results, strategy = hybrid.recommend(profile, top_k=3)
        assert strategy == "cold_start_popularity"
        assert len(results) > 0

    def test_session_user_gets_content_strategy(self, hybrid):
        profile = UserProfile(
            user_id=9998,
            recent_clicks=[1],
            total_interactions=1,
            is_cold_start=True,
        )
        results, strategy = hybrid.recommend(profile, top_k=3)
        assert strategy in ("cold_start_content", "hybrid")

    def test_returning_user_gets_hybrid(self, hybrid):
        profile = UserProfile(
            user_id=1,
            recent_clicks=[1, 3],
            total_interactions=5,
            is_cold_start=False,
        )
        results, strategy = hybrid.recommend(profile, top_k=3)
        assert strategy in ("hybrid", "cold_start_content")

    def test_results_are_scored_items(self, hybrid):
        from app.models.domain import ScoredItem
        profile = UserProfile(user_id=9999, is_cold_start=True)
        results, _ = hybrid.recommend(profile)
        for item in results:
            assert isinstance(item, ScoredItem)
            assert 0.0 <= item.score <= 1.0
            assert item.title
            assert item.reason

    def test_top_k_is_respected(self, hybrid):
        profile = UserProfile(user_id=9999, is_cold_start=True)
        results, _ = hybrid.recommend(profile, top_k=2)
        assert len(results) <= 2

    def test_no_duplicate_item_ids(self, hybrid):
        profile = UserProfile(user_id=1, recent_clicks=[1, 3], total_interactions=5)
        results, _ = hybrid.recommend(profile, top_k=5)
        ids = [r.item_id for r in results]
        assert len(ids) == len(set(ids))
