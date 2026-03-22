"""
Utility helpers used across services.
"""

import json
from typing import Any
from app.utils.constants import ALL_GENRES


def genres_to_vector(genre_string: str) -> dict[str, float]:
    """
    Convert a pipe-separated genre string like 'Action|Comedy|Drama'
    into a normalised dict: {'Action': 0.33, 'Comedy': 0.33, 'Drama': 0.33}.
    """
    genres = [g.strip() for g in genre_string.split("|") if g.strip()]
    if not genres:
        return {}
    weight = 1.0 / len(genres)
    return {g: weight for g in genres if g in ALL_GENRES}


def merge_genre_affinities(
    existing: dict[str, float],
    new_signal: dict[str, float],
    decay: float = 0.1,
) -> dict[str, float]:
    """
    Incrementally update a user's genre affinity vector.
    Uses an exponential moving average: new = (1 - decay) * old + decay * signal.
    """
    merged = dict(existing)
    for genre, weight in new_signal.items():
        old = merged.get(genre, 0.0)
        merged[genre] = round((1 - decay) * old + decay * weight, 4)
    return merged


def safe_json_loads(value: str | None, default: Any = None) -> Any:
    """Parse a JSON string, returning `default` on failure."""
    if value is None:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        return default


def normalise_scores(scores: dict[int, float]) -> dict[int, float]:
    """Min-max normalise a dict of {item_id: score} to [0, 1]."""
    if not scores:
        return scores
    min_v = min(scores.values())
    max_v = max(scores.values())
    rng = max_v - min_v
    if rng == 0:
        return {k: 1.0 for k in scores}
    return {k: round((v - min_v) / rng, 4) for k, v in scores.items()}
