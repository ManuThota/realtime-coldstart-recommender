"""
Event endpoints: record user interactions (clicks, views, etc.).

POST /events/click is the main real-time trigger:
  1. Validates the item exists.
  2. Logs the interaction to SQLite.
  3. Immediately updates the user's Redis profile.
  4. Invalidates stale recommendation cache.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.models.schemas import ClickEvent, ClickEventResponse
from app.core.redis_client import get_redis
from app.services.cache_service import CacheService
from app.services.profile_updater import ProfileUpdater
from app.services.event_service import EventService
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "/events/click",
    response_model=ClickEventResponse,
    summary="Record a click event and update user profile in real time",
)
def record_click(event: ClickEvent, db: Session = Depends(get_db)):
    """
    Record that a user clicked an item.

    This is the real-time trigger: after this call, the next
    GET /recommend/{user_id} will reflect the updated preferences.

    Example request:
    ```json
    {"user_id": 42, "item_id": 7, "context": "home"}
    ```

    Example response:
    ```json
    {"status": "ok", "user_id": 42, "item_id": 7, "profile_updated": true}
    ```
    """
    cache = CacheService(get_redis())
    updater = ProfileUpdater(cache)
    service = EventService(cache, updater)

    updated = service.handle_click(db, event.user_id, event.item_id)
    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"Item {event.item_id} not found. Cannot record click.",
        )

    return ClickEventResponse(
        status="ok",
        user_id=event.user_id,
        item_id=event.item_id,
        profile_updated=True,
    )
