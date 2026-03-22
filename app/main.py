"""
FastAPI application entry point.

At startup:
  1. Creates DB tables and seeds sample data.
  2. Loads all items from DB and fits the ContentRecommender (TF-IDF).
  3. Loads all interactions from DB and trains the CollaborativeRecommender (LightFM).
  4. Constructs the HybridRecommender with both models.

Models are held as module-level globals and shared across requests (read-only).
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.core.logging import setup_logging, get_logger
from app.core.redis_client import get_redis, close_redis
from app.db.database import create_tables, SessionLocal, Interaction
from app.db.seed import seed_database
from app.db import queries
from app.services.content_recommender import ContentRecommender
from app.services.collaborative_recommender import CollaborativeRecommender
from app.services.hybrid_recommender import HybridRecommender
from app.api import routes_health, routes_recommend, routes_events, routes_items

setup_logging()
logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Module-level model globals — initialised in lifespan, read-only in routes
# ---------------------------------------------------------------------------
content_rec: ContentRecommender = ContentRecommender()
collab_rec: CollaborativeRecommender = CollaborativeRecommender()
hybrid_rec: HybridRecommender | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs once at startup (before yield) and once at shutdown (after yield).
    This is the recommended FastAPI pattern for resource management.
    """
    global hybrid_rec

    logger.info("=== Application startup ===")

    # 1. Ensure tables exist and seed if empty
    create_tables()
    seed_database()

    # 2. Warm up Redis connection
    try:
        get_redis().ping()
        logger.info("Redis connection OK.")
    except Exception as e:
        logger.warning("Redis not reachable at startup: %s", e)

    # 3. Load all data from DB
    db = SessionLocal()
    try:
        all_items = queries.get_all_items(db)
        logger.info("Loaded %d items from database.", len(all_items))

        item_dicts = [
            {
                "id": item.id,
                "title": item.title,
                "genres": item.genres or "",
                "tags": item.tags or "",
                "overview": item.overview or "",
            }
            for item in all_items
        ]
        item_lookup = {d["id"]: d for d in item_dicts}
        popularity_scores = {item.id: item.popularity_score for item in all_items}

        # 4. Fit content-based model (TF-IDF)
        content_rec.fit(item_dicts)

        # 5. Train collaborative model (LightFM)
        interactions_orm = db.query(Interaction).all()
        interactions = [
            {"user_id": ix.user_id, "item_id": ix.item_id, "weight": 1.0}
            for ix in interactions_orm
        ]
        logger.info("Training collaborative model on %d interactions...", len(interactions))
        collab_rec.fit(interactions)

        # 6. Wire up hybrid recommender
        hybrid_rec = HybridRecommender(
            content_rec=content_rec,
            collab_rec=collab_rec,
            item_lookup=item_lookup,
            popularity_scores=popularity_scores,
        )
        logger.info("=== All models ready. Application is live. ===")

    except Exception as e:
        logger.error("Model loading failed: %s", e, exc_info=True)
        raise
    finally:
        db.close()

    yield  # Application runs here

    # Shutdown
    close_redis()
    logger.info("=== Application shutdown complete. ===")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Real-Time Cold-Start Recommender",
    description=(
        "A hybrid recommendation engine combining Collaborative Filtering (LightFM) "
        "and Content-Based Filtering (TF-IDF), with real-time Redis profile updates "
        "on click events to solve the cold-start problem."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Register route groups
app.include_router(routes_health.router, tags=["Health"])
app.include_router(routes_recommend.router, tags=["Recommendations"])
app.include_router(routes_events.router, tags=["Events"])
app.include_router(routes_items.router, tags=["Items"])
