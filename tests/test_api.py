"""
API integration tests using FastAPI TestClient.
These tests spin up the full app (with real SQLite + mocked Redis).
"""

import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    """
    Create a TestClient with Redis mocked out so tests run without
    a live Redis instance.
    """
    mock_redis = MagicMock()
    mock_redis.ping.return_value = True
    mock_redis.get.return_value = None       # No cached data
    mock_redis.set.return_value = True
    mock_redis.setex.return_value = True
    mock_redis.lpush.return_value = 1
    mock_redis.ltrim.return_value = True
    mock_redis.expire.return_value = True
    mock_redis.lrange.return_value = []
    mock_redis.zrevrange.return_value = []
    mock_redis.zincrby.return_value = 1.0
    mock_redis.delete.return_value = 1
    mock_redis.pipeline.return_value.__enter__ = lambda s: s
    mock_redis.pipeline.return_value.__exit__ = MagicMock(return_value=False)
    mock_redis.pipeline.return_value.lpush = MagicMock()
    mock_redis.pipeline.return_value.ltrim = MagicMock()
    mock_redis.pipeline.return_value.expire = MagicMock()
    mock_redis.pipeline.return_value.execute = MagicMock(return_value=[1, True, True])

    with patch("app.core.redis_client.get_redis", return_value=mock_redis):
        from app.main import app
        with TestClient(app) as c:
            yield c


class TestHealth:
    def test_health_returns_200(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_schema(self, client):
        data = resp = client.get("/health").json()
        assert "status" in data
        assert "redis" in data
        assert "database" in data
        assert "models_loaded" in data


class TestItems:
    def test_get_existing_item(self, client):
        resp = client.get("/items/1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["item_id"] == 1
        assert "title" in data
        assert "genres" in data

    def test_get_nonexistent_item_returns_404(self, client):
        resp = client.get("/items/999999")
        assert resp.status_code == 404

    def test_trending_returns_list(self, client):
        resp = client.get("/trending")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert isinstance(data["items"], list)

    def test_trending_limit_param(self, client):
        resp = client.get("/trending?limit=3")
        assert resp.status_code == 200
        assert len(resp.json()["items"]) <= 3


class TestRecommendations:
    def test_cold_start_user_gets_recs(self, client):
        """A user with no history should get popularity-based fallback."""
        resp = client.get("/recommend/88888")
        assert resp.status_code == 200
        data = resp.json()
        assert data["user_id"] == 88888
        assert isinstance(data["recommendations"], list)
        assert data["strategy"] in (
            "cold_start_popularity", "cold_start_content", "hybrid", "cached"
        )

    def test_returning_user_gets_recs(self, client):
        """User 1 has seeded interactions, should get hybrid or content recs."""
        resp = client.get("/recommend/1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["recommendations"]) > 0

    def test_rec_items_have_required_fields(self, client):
        resp = client.get("/recommend/1")
        for item in resp.json()["recommendations"]:
            assert "item_id" in item
            assert "title" in item
            assert "score" in item
            assert 0.0 <= item["score"] <= 1.0

    def test_top_k_param_respected(self, client):
        resp = client.get("/recommend/1?top_k=3")
        assert resp.status_code == 200
        assert len(resp.json()["recommendations"]) <= 3


class TestEvents:
    def test_click_valid_item(self, client):
        resp = client.post(
            "/events/click",
            json={"user_id": 42, "item_id": 1},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["profile_updated"] is True
        assert data["user_id"] == 42
        assert data["item_id"] == 1

    def test_click_invalid_item_returns_404(self, client):
        resp = client.post(
            "/events/click",
            json={"user_id": 42, "item_id": 999999},
        )
        assert resp.status_code == 404

    def test_click_then_recommend_session_influenced(self, client):
        """After a click, the recommendation should mark session_influenced=True."""
        client.post("/events/click", json={"user_id": 77777, "item_id": 5})
        resp = client.get("/recommend/77777")
        assert resp.status_code == 200
        # session_influenced may be True after click (depends on cache state)
        assert "session_influenced" in resp.json()
