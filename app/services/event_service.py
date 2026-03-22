"""
Event service: orchestrates what happens when a user event arrives.

Currently supports click events; easily extended to view, like, share, etc.
"""

from sqlalchemy.orm import Session
from app.core.logging import get_logger
from app.services.cache_service import CacheService
from app.services.profile_updater import ProfileUpdater
from app.db import queries

logger = get_logger(__name__)


class EventService:
    def __init__(self, cache: CacheService, profile_updater: ProfileUpdater):
        self.cache = cache
        self.profile_updater = profile_updater

    def handle_click(self, db: Session, user_id: int, item_id: int) -> bool:
        """
        Process a click event end-to-end:
        1. Validate item exists in DB.
        2. Persist interaction to DB (for model retraining later).
        3. Update real-time profile in Redis.

        Returns True if the profile was updated, False if item not found.
        """
        item = queries.get_item_by_id(db, item_id)
        if item is None:
            logger.warning("Click on unknown item %d by user %d", item_id, user_id)
            return False

        # Persist to DB for future retraining
        queries.record_interaction(db, user_id, item_id, event_type="click")

        # Real-time Redis update
        self.profile_updater.on_click(
            user_id=user_id,
            item_id=item_id,
            item_genres=item.genres or "",
        )
        return True
