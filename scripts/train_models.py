"""
Offline model training script.

Run after accumulating new interactions in the database:
  python scripts/train_models.py

This script:
  1. Loads all items and interactions from SQLite.
  2. Fits the ContentRecommender (TF-IDF).
  3. Trains the CollaborativeRecommender (LightFM WARP).
  4. Pickles both models to data/processed/ for inspection.

In a production system this would run as a scheduled job (cron, Airflow, etc.)
and the API would hot-reload the new models without downtime.
"""

import sys
import os
import pickle

# Allow running from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.logging import setup_logging, get_logger
from app.db.database import SessionLocal, Interaction, create_tables
from app.db.seed import seed_database
from app.db import queries
from app.services.content_recommender import ContentRecommender
from app.services.collaborative_recommender import CollaborativeRecommender

setup_logging()
logger = get_logger(__name__)


def main():
    # Ensure tables and seed data exist
    create_tables()
    seed_database()

    db = SessionLocal()
    try:
        # --- Load items ---
        all_items = queries.get_all_items(db)
        logger.info("Loaded %d items.", len(all_items))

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

        # --- Fit content model ---
        logger.info("Fitting ContentRecommender (TF-IDF)...")
        content_rec = ContentRecommender()
        content_rec.fit(item_dicts)
        logger.info("ContentRecommender fitted.")

        # --- Load interactions ---
        interactions_orm = db.query(Interaction).all()
        interactions = [
            {"user_id": ix.user_id, "item_id": ix.item_id, "weight": 1.0}
            for ix in interactions_orm
        ]
        logger.info("Loaded %d interactions.", len(interactions))

        # --- Train collaborative model ---
        logger.info("Training CollaborativeRecommender (LightFM WARP)...")
        collab_rec = CollaborativeRecommender(n_components=30, epochs=20)
        collab_rec.fit(interactions)
        logger.info("CollaborativeRecommender trained.")

        # --- Save models ---
        os.makedirs("data/processed", exist_ok=True)

        with open("data/processed/content_rec.pkl", "wb") as f:
            pickle.dump(content_rec, f)
        logger.info("ContentRecommender saved to data/processed/content_rec.pkl")

        with open("data/processed/collab_rec.pkl", "wb") as f:
            pickle.dump(collab_rec, f)
        logger.info("CollaborativeRecommender saved to data/processed/collab_rec.pkl")

        logger.info("Training complete.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
