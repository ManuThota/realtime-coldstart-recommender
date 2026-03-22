"""
Convenience script: create tables, seed the database, and verify the data.

Usage:
  python scripts/load_sample_data.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.logging import setup_logging, get_logger
from app.db.database import create_tables, SessionLocal
from app.db.seed import seed_database
from app.db import queries

setup_logging()
logger = get_logger(__name__)


def main():
    logger.info("Creating tables...")
    create_tables()

    logger.info("Seeding database...")
    seed_database()

    db = SessionLocal()
    try:
        items = queries.get_all_items(db)
        popular = queries.get_popular_items(db, limit=5)

        logger.info("Database ready:")
        logger.info("  Total items: %d", len(items))
        logger.info("  Top 5 popular items:")
        for item in popular:
            logger.info(
                "    [%d] %s (%s) — popularity: %.2f",
                item.id, item.title, item.genres, item.popularity_score,
            )
    finally:
        db.close()

    logger.info("Done. Run the API with: uvicorn app.main:app --reload")


if __name__ == "__main__":
    main()
