"""
Item endpoints: fetch a single item, browse trending items.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.db import queries
from app.models.schemas import ItemResponse, TrendingResponse
from app.core.redis_client import get_redis
from app.services.cache_service import CacheService
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/items/{item_id}",
    response_model=ItemResponse,
    summary="Get item details by ID",
)
def get_item(item_id: int, db: Session = Depends(get_db)):
    """
    Fetch metadata for a single item.

    Example response:
    ```json
    {
      "item_id": 1,
      "title": "The Dark Knight",
      "genres": "Action|Crime|Drama",
      "tags": "batman|superhero|christopher nolan",
      "overview": "Batman fights the Joker in Gotham City.",
      "popularity_score": 0.98
    }
    ```
    """
    item = queries.get_item_by_id(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail=f"Item {item_id} not found")

    return ItemResponse(
        item_id=item.id,
        title=item.title,
        genres=item.genres,
        tags=item.tags,
        overview=item.overview,
        popularity_score=item.popularity_score,
    )


@router.get(
    "/trending",
    response_model=TrendingResponse,
    summary="Get trending items based on real-time click counts",
)
def get_trending(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Returns trending items ranked by real-time click events (Redis sorted set).
    Falls back to static popularity scores if no click data exists yet.
    """
    cache = CacheService(get_redis())

    # Try Redis real-time trending first
    trending_ids = cache.get_trending_ids(limit=limit)

    if trending_ids:
        items = queries.get_items_by_ids(db, trending_ids)
        # Preserve the Redis ranking order
        item_map = {i.id: i for i in items}
        ordered = [item_map[iid] for iid in trending_ids if iid in item_map]
    else:
        # Fall back to static popularity from DB
        ordered = queries.get_popular_items(db, limit=limit)

    return TrendingResponse(
        items=[
            ItemResponse(
                item_id=i.id,
                title=i.title,
                genres=i.genres,
                tags=i.tags,
                overview=i.overview,
                popularity_score=i.popularity_score,
            )
            for i in ordered
        ]
    )
