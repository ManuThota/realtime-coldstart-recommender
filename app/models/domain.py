"""
Internal domain models (not exposed directly via API).
These are used between service layers.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class UserProfile:
    """
    Lightweight in-memory representation of a user's taste state.
    Stored and retrieved from Redis as JSON.
    """
    user_id: int
    genre_affinity: dict[str, float] = field(default_factory=dict)
    # IDs of recently clicked items (ordered, most recent first)
    recent_clicks: list[int] = field(default_factory=list)
    total_interactions: int = 0
    is_cold_start: bool = True

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "genre_affinity": self.genre_affinity,
            "recent_clicks": self.recent_clicks,
            "total_interactions": self.total_interactions,
            "is_cold_start": self.is_cold_start,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "UserProfile":
        return cls(
            user_id=data["user_id"],
            genre_affinity=data.get("genre_affinity", {}),
            recent_clicks=data.get("recent_clicks", []),
            total_interactions=data.get("total_interactions", 0),
            is_cold_start=data.get("is_cold_start", True),
        )


@dataclass
class ScoredItem:
    """An item paired with a blended recommendation score."""
    item_id: int
    title: str
    genres: str
    score: float
    reason: str
    tags: Optional[str] = None
    overview: Optional[str] = None
