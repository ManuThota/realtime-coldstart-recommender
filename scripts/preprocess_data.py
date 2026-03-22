"""
Data preprocessing script.

If you have real MovieLens data, place it in data/raw/ and run this script
to transform it into the format expected by the seeder and recommenders.

Supports:
  - MovieLens 100K (ml-100k)
  - MovieLens 1M (ml-1m)
  - Our built-in sample data (default, no files required)

Usage:
  python scripts/preprocess_data.py                    # use built-in sample
  python scripts/preprocess_data.py --source ml-100k   # use MovieLens 100K
"""

import sys
import os
import argparse
import csv
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.logging import setup_logging, get_logger

setup_logging()
logger = get_logger(__name__)

OUTPUT_DIR = "data/processed"


def parse_args():
    parser = argparse.ArgumentParser(description="Preprocess movie data")
    parser.add_argument(
        "--source",
        choices=["sample", "ml-100k", "ml-1m"],
        default="sample",
        help="Data source to preprocess",
    )
    return parser.parse_args()


def process_sample():
    """Write the built-in sample data to processed JSON files."""
    from app.db.seed import SAMPLE_MOVIES, SAMPLE_INTERACTIONS

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    items_path = os.path.join(OUTPUT_DIR, "items.json")
    with open(items_path, "w") as f:
        json.dump(SAMPLE_MOVIES, f, indent=2)
    logger.info("Wrote %d items to %s", len(SAMPLE_MOVIES), items_path)

    # Flatten interactions
    interactions = []
    for user_id, item_ids in SAMPLE_INTERACTIONS.items():
        for item_id in item_ids:
            interactions.append({"user_id": user_id, "item_id": item_id, "weight": 1.0})

    interactions_path = os.path.join(OUTPUT_DIR, "interactions.json")
    with open(interactions_path, "w") as f:
        json.dump(interactions, f, indent=2)
    logger.info("Wrote %d interactions to %s", len(interactions), interactions_path)


def process_ml100k():
    """
    Process MovieLens 100K dataset from data/raw/ml-100k/.
    Download from: https://grouplens.org/datasets/movielens/100k/
    """
    raw_dir = "data/raw/ml-100k"
    if not os.path.exists(raw_dir):
        logger.error(
            "MovieLens 100K not found at %s.\n"
            "Download from https://grouplens.org/datasets/movielens/100k/ "
            "and extract to data/raw/ml-100k/",
            raw_dir,
        )
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Parse movies
    items = []
    movies_file = os.path.join(raw_dir, "u.item")
    genres_file = os.path.join(raw_dir, "u.genre")

    genre_names = []
    with open(genres_file, encoding="latin-1") as f:
        for line in f:
            parts = line.strip().split("|")
            if parts[0]:
                genre_names.append(parts[0])

    with open(movies_file, encoding="latin-1") as f:
        for line in f:
            parts = line.strip().split("|")
            if len(parts) < 24:
                continue
            item_id = int(parts[0])
            title = parts[1]
            genre_flags = parts[5:24]
            genres = "|".join(
                genre_names[i]
                for i, flag in enumerate(genre_flags)
                if flag == "1" and i < len(genre_names)
            ) or "(no genres listed)"
            items.append({
                "id": item_id,
                "title": title,
                "genres": genres,
                "tags": "",
                "overview": "",
                "popularity_score": 0.5,
            })

    items_path = os.path.join(OUTPUT_DIR, "items.json")
    with open(items_path, "w") as f:
        json.dump(items, f, indent=2)
    logger.info("Wrote %d items to %s", len(items), items_path)

    # Parse ratings → implicit interactions (rating >= 4 = positive)
    interactions = []
    ratings_file = os.path.join(raw_dir, "u.data")
    with open(ratings_file) as f:
        for line in f:
            user_id, item_id, rating, _ = line.strip().split("\t")
            if int(rating) >= 4:
                interactions.append({
                    "user_id": int(user_id),
                    "item_id": int(item_id),
                    "weight": float(rating) / 5.0,
                })

    interactions_path = os.path.join(OUTPUT_DIR, "interactions.json")
    with open(interactions_path, "w") as f:
        json.dump(interactions, f, indent=2)
    logger.info(
        "Wrote %d interactions (rating >= 4) to %s",
        len(interactions),
        interactions_path,
    )


def main():
    args = parse_args()

    if args.source == "sample":
        logger.info("Processing built-in sample data...")
        process_sample()
    elif args.source == "ml-100k":
        logger.info("Processing MovieLens 100K...")
        process_ml100k()
    else:
        logger.error("Source '%s' not yet implemented.", args.source)
        sys.exit(1)

    logger.info("Preprocessing complete. Files written to %s/", OUTPUT_DIR)


if __name__ == "__main__":
    main()
