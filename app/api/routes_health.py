"""
Health check endpoint.
Returns status of the API, Redis connection, database, and model readiness.
"""

from fastapi import APIRouter
from sqlalchemy import text
from app.models.schemas import HealthResponse
from app.core.redis_client import get_redis
from app.db.database import SessionLocal
from app.core.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/health", response_model=HealthResponse, summary="System health check")
def health_check():
    # Check Redis
    redis_status = "ok"
    try:
        get_redis().ping()
    except Exception as e:
        redis_status = f"unavailable: {e}"

    # Check database
    db_status = "ok"
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception as e:
        db_status = f"unavailable: {e}"

    # Check models — import the globals from main
    models_loaded = False
    try:
        from app.main import collab_rec, content_rec
        models_loaded = collab_rec.is_ready and content_rec._fitted
    except Exception:
        pass

    return HealthResponse(
        status="ok",
        redis=redis_status,
        database=db_status,
        models_loaded=models_loaded,
    )
