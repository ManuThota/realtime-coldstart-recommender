"""
Recommendation endpoint.

GET /recommend/{user_id} is the hot path. It:
  1. Checks the Redis recommendation cache.
  2. On cache miss, loads the user profile from Redis.
  3. Calls HybridRecommender to blend CF + content + popularity scores.
  4. Caches the result and returns it.

The cache is invalidated on every click event, so the next call
always reflects the user's most recent preferences.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.schemas import RecommendationResponse, RecommendedItem
from app.core.redis_client import get_redis
from app.services.cache_service import CacheService
from app.services.profile_updater import ProfileUpdater
from app.core.config import get_settings
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)
settings = get_settings()


@router.get(
    "/recommend/{user_id}",
    response_model=RecommendationResponse,
    summary="Get personalised recommendations for a user",
)
def get_recommendations(
    user_id: int,
    top_k: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Returns a ranked list of movie recommendations for the given user.

    **Strategy logic:**
    - New user (no history): popularity-based fallback
    - Session-active user (1-2 clicks): content-based on recent clicks
    - Returning user (3+ interactions): collaborative + content + popularity blend

    Recommendations are cached in Redis for 5 minutes and invalidated on click events.

    Example response:
    ```json
    {
      "user_id": 42,
      "strategy": "hybrid",
      "session_influenced": true,
      "recommendations": [
        {"item_id": 2, "title": "Inception", "genres": "Action|Sci-Fi|Thriller",
         "score": 0.87, "reason": "Viewers like you also enjoyed this"}
      ]
    }
    ```
    """
    # Late import to avoid circular dependency (main sets this global at startup)
    from app.main import hybrid_rec

    cache = CacheService(get_redis())

    # --- Cache hit ---
    cached = cache.get_cached_recs(user_id)
    if cached:
        logger.debug("Cache hit for user %d", user_id)
        return RecommendationResponse(
            user_id=user_id,
            strategy="cached",
            recommendations=[RecommendedItem(**r) for r in cached],
            session_influenced=True,
        )

    # --- Cache miss: compute fresh recommendations ---
    updater = ProfileUpdater(cache)
    profile = updater.get_or_init_profile(user_id)

    results, strategy = hybrid_rec.recommend(profile, top_k=top_k)

    rec_list = [
        RecommendedItem(
            item_id=r.item_id,
            title=r.title,
            genres=r.genres,
            score=r.score,
            reason=r.reason,
        )
        for r in results
    ]

    # Cache for subsequent calls
    cache.set_cached_recs(user_id, [r.model_dump() for r in rec_list])

    return RecommendationResponse(
        user_id=user_id,
        strategy=strategy,
        recommendations=rec_list,
        session_influenced=bool(profile.recent_clicks),
    )
