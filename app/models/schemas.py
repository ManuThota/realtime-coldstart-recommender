"""
Pydantic schemas for API request / response validation.
These are the contract between the client and the service layer.
"""

from pydantic import BaseModel, Field
from typing import Optional


# ---------------------------------------------------------------------------
# Recommendation schemas
# ---------------------------------------------------------------------------

class RecommendedItem(BaseModel):
    item_id: int
    title: str
    genres: str
    score: float = Field(..., ge=0.0, le=1.0, description="Blended relevance score")
    reason: str = Field(..., description="Why this item was recommended")


class RecommendationResponse(BaseModel):
    user_id: int
    strategy: str = Field(..., description="cold_start | collaborative | hybrid")
    recommendations: list[RecommendedItem]
    session_influenced: bool = Field(
        False, description="True if recent session clicks affected this result"
    )


# ---------------------------------------------------------------------------
# Event schemas
# ---------------------------------------------------------------------------

class ClickEvent(BaseModel):
    user_id: int
    item_id: int
    context: Optional[str] = Field(None, description="Optional page context, e.g. 'home'")


class ClickEventResponse(BaseModel):
    status: str
    user_id: int
    item_id: int
    profile_updated: bool


# ---------------------------------------------------------------------------
# Item schemas
# ---------------------------------------------------------------------------

class ItemResponse(BaseModel):
    item_id: int
    title: str
    genres: str
    tags: Optional[str] = None
    overview: Optional[str] = None
    popularity_score: float = 0.0


class TrendingResponse(BaseModel):
    items: list[ItemResponse]


# ---------------------------------------------------------------------------
# Health schema
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    redis: str
    database: str
    models_loaded: bool
