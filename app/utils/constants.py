"""Shared constants used across the project."""

# Redis key templates
REDIS_USER_PROFILE = "user:profile:{user_id}"
REDIS_USER_CLICKS = "user:clicks:{user_id}"
REDIS_REC_CACHE = "recs:cache:{user_id}"
REDIS_TRENDING = "trending:global"
REDIS_ITEM_META = "item:meta:{item_id}"

# How many recent clicks to keep per user in Redis
MAX_RECENT_CLICKS = 50

# Minimum interactions before a user is no longer "cold"
COLD_START_THRESHOLD = 3

# Genre list used for affinity vectors
ALL_GENRES = [
    "Action", "Adventure", "Animation", "Children", "Comedy",
    "Crime", "Documentary", "Drama", "Fantasy", "Film-Noir",
    "Horror", "Musical", "Mystery", "Romance", "Sci-Fi",
    "Thriller", "War", "Western", "(no genres listed)",
]
