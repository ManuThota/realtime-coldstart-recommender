# System Architecture

## Overview

The Real-Time Cold-Start Recommender is built around three core design principles:

1. **Separation of hot path and cold path** — Redis serves recommendations in microseconds; SQLite persists data for periodic retraining without touching latency.
2. **Graceful degradation** — the system always returns something useful, from pure popularity fallback to full hybrid blending.
3. **Stateless API** — all user state lives in Redis, so the API can scale horizontally without sticky sessions.

---

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          CLIENT LAYER                                   │
│                                                                         │
│   Streamlit UI ──────────────────────────────────────────────────────┐  │
│   curl / HTTP client ────────────────────────────────────────────────┤  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          FASTAPI LAYER                                  │
│                                                                         │
│   GET  /health           ──► HealthCheck (Redis ping + DB probe)        │
│   GET  /recommend/{id}   ──► RecommendationRoute                        │
│   POST /events/click     ──► EventRoute                                 │
│   GET  /items/{id}       ──► ItemRoute                                  │
│   GET  /trending         ──► TrendingRoute                              │
└─────────────────────────────────────────────────────────────────────────┘
          │                                    │
          ▼                                    ▼
┌──────────────────────┐          ┌────────────────────────────────────┐
│   SERVICE LAYER      │          │         DATA LAYER                 │
│                      │          │                                    │
│  HybridRecommender   │          │  Redis                             │
│    ├── CF (LightFM)  │◄────────►│    user:profile:{id}   (JSON)     │
│    ├── Content (TFIDF│          │    user:clicks:{id}    (List)      │
│    └── Popularity    │          │    recs:cache:{id}     (JSON)      │
│                      │          │    trending:global     (ZSet)      │
│  ProfileUpdater      │◄────────►│    item:meta:{id}      (JSON)      │
│  EventService        │          │                                    │
│  CacheService        │          │  SQLite                            │
│                      │◄────────►│    items               (table)     │
│                      │          │    interactions        (table)     │
└──────────────────────┘          └────────────────────────────────────┘
```

---

## Request Lifecycle: GET /recommend/{user_id}

```
Request arrives
      │
      ▼
Check Redis recs:cache:{user_id}
      │
      ├── CACHE HIT ──► return cached result (sub-millisecond)
      │
      └── CACHE MISS
              │
              ▼
         Load user:profile:{user_id} from Redis
         Load user:clicks:{user_id} list from Redis
              │
              ▼
         Determine strategy:
         ┌─────────────────────────────────────────────┐
         │ interactions >= 3 AND user in CF model?     │
         │   YES → Hybrid (CF 50% + Content 30% + Pop 20%)│
         │                                             │
         │ recent_clicks > 0?                          │
         │   YES → Content (60%) + Popularity (40%)    │
         │                                             │
         │ Neither → Pure Popularity fallback          │
         └─────────────────────────────────────────────┘
              │
              ▼
         Run selected components:
           ├── CollaborativeRecommender.get_recommendations()
           ├── ContentRecommender.get_similar_items()
           └── popularity_scores dict lookup
              │
              ▼
         Normalise each score signal to [0, 1]
              │
              ▼
         Blend: score = w_cf * cf + w_content * content + w_pop * pop
              │
              ▼
         Apply session boost (+10% content sim to last click)
              │
              ▼
         Sort, take top-K, build ScoredItem list
              │
              ▼
         Cache result in Redis (TTL: 5 min)
              │
              ▼
         Return RecommendationResponse
```

---

## Request Lifecycle: POST /events/click

```
Click event arrives {user_id, item_id}
      │
      ▼
Validate item exists in SQLite
      │
      ├── NOT FOUND ──► 404 error
      │
      └── FOUND
              │
              ▼
         Record Interaction in SQLite (async-safe append)
              │
              ▼
         Redis pipeline (atomic):
           ├── LPUSH user:clicks:{user_id} item_id
           ├── LTRIM user:clicks:{user_id} 0 49   (cap at 50)
           └── EXPIRE user:clicks:{user_id} 1800
              │
              ▼
         Load user:profile:{user_id} (or init blank)
              │
              ▼
         Update genre_affinity via EMA:
           new[genre] = 0.85 * old[genre] + 0.15 * click_signal[genre]
              │
              ▼
         Increment total_interactions
         Update is_cold_start flag (False if >= 3 interactions)
              │
              ▼
         SETEX user:profile:{user_id} 1800 (persist updated profile)
              │
              ▼
         DEL recs:cache:{user_id}   (invalidate stale cache)
              │
              ▼
         ZINCRBY trending:global 1.0 item_id
              │
              ▼
         Return 200 OK {profile_updated: true}
```

---

## Model Architecture

### Content-Based Recommender (TF-IDF)

```
Item metadata:
  title + genres×3 + tags + overview
         │
         ▼
  TF-IDF vectorisation
  (max 5000 features, unigrams + bigrams, English stopwords removed)
         │
         ▼
  Sparse TF-IDF matrix  [n_items × vocab_size]
         │
  Query: mean vector of liked items
         │
         ▼
  Cosine similarity against all rows
         │
         ▼
  Top-K items by similarity score
```

**Strengths:** works with zero interaction history, handles new items  
**Weaknesses:** limited by metadata quality, no serendipity

### Collaborative Recommender (LightFM WARP)

```
Interactions: [(user_id, item_id, weight)]
         │
         ▼
  LightFM Dataset.fit() — maps external IDs to internal indices
         │
         ▼
  Sparse interaction matrix [n_users × n_items]
         │
         ▼
  LightFM(loss='warp', n_components=30).fit()
  WARP = Weighted Approximate-Rank Pairwise
    → optimises for ranking (not just rating prediction)
    → great for implicit feedback (clicks, views)
         │
         ▼
  model.predict(user_id, all_item_ids) → latent factor scores
         │
         ▼
  Rank and filter → Top-K recommendations
```

**Strengths:** captures latent taste patterns, discovers non-obvious matches  
**Weaknesses:** requires interaction history, cold-start blind spot

### Hybrid Blending

```
CF scores  ──[normalise]──┐
Content scores ─[normalise]─┼──► weighted sum ──► session boost ──► Top-K
Popularity ────[normalise]─┘
```

Weights are configurable via environment variables and read at blend time, enabling live tuning without redeployment.

---

## Scaling Considerations

### Current (MVP)
- Single-process FastAPI + SQLite + single Redis node
- Models loaded in-process at startup
- Suitable for: demo, portfolio, development

### Production Path

```
Current:                          Production:
                                  
FastAPI (1 process)           →   FastAPI (multiple workers / replicas)
SQLite                        →   PostgreSQL + connection pool
Single Redis                  →   Redis Cluster (horizontal sharding)
HTTP click events             →   Kafka topic → consumer workers
In-process model inference    →   Dedicated inference service
Manual retraining             →   Airflow DAG (nightly batch retrain)
TF-IDF cosine search          →   Qdrant/Pinecone (ANN at scale)
```

### Estimated capacity (current setup)
- Redis: ~10,000 user profiles in ~50 MB
- SQLite: handles ~100K interactions before write contention
- Content model: 50–10,000 items, <100ms similarity search
- CF model: 10,000 users × 10,000 items trained in ~2 min on CPU

---

## Security Notes (for production hardening)
- Add API key authentication (FastAPI `Depends` + header check)
- Rate-limit `/events/click` to prevent profile poisoning
- Validate `user_id` ownership (JWT claims)
- Use Redis AUTH + TLS in production
- Sanitise all user-supplied fields before DB insertion (SQLAlchemy ORM handles this)
