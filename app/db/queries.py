"""
Database query helpers. Keep SQL/ORM logic here, not in service files.
"""

from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.db.database import Item, Interaction
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_item_by_id(db: Session, item_id: int) -> Item | None:
    return db.query(Item).filter(Item.id == item_id).first()


def get_all_items(db: Session) -> list[Item]:
    return db.query(Item).all()


def get_items_by_ids(db: Session, item_ids: list[int]) -> list[Item]:
    return db.query(Item).filter(Item.id.in_(item_ids)).all()


def get_popular_items(db: Session, limit: int = 20) -> list[Item]:
    """Return items sorted by pre-computed popularity score."""
    return (
        db.query(Item)
        .order_by(desc(Item.popularity_score))
        .limit(limit)
        .all()
    )


def get_user_interacted_item_ids(db: Session, user_id: int) -> list[int]:
    """Return all item IDs a user has interacted with (for exclusion)."""
    rows = (
        db.query(Interaction.item_id)
        .filter(Interaction.user_id == user_id)
        .distinct()
        .all()
    )
    return [r[0] for r in rows]


def record_interaction(
    db: Session, user_id: int, item_id: int, event_type: str = "click"
) -> None:
    from datetime import datetime, timezone
    interaction = Interaction(
        user_id=user_id,
        item_id=item_id,
        event_type=event_type,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    db.add(interaction)
    db.commit()


def get_user_interaction_count(db: Session, user_id: int) -> int:
    return (
        db.query(func.count(Interaction.id))
        .filter(Interaction.user_id == user_id)
        .scalar()
        or 0
    )
