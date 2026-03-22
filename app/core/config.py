"""
Application configuration using Pydantic Settings.
Values are loaded from environment variables or .env file.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 300       # Cached recommendations expire in 5 min
    SESSION_TTL_SECONDS: int = 1800    # Session data expires in 30 min

    # Database
    DATABASE_URL: str = "sqlite:///./data/recommender.db"

    # Model paths
    MODEL_PATH: str = "./data/processed/"

    # Recommendation blending weights
    TOP_K_RECOMMENDATIONS: int = 10
    COLLAB_WEIGHT: float = 0.5
    CONTENT_WEIGHT: float = 0.3
    POPULARITY_WEIGHT: float = 0.2

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance (avoids re-reading env on each request)."""
    return Settings()
