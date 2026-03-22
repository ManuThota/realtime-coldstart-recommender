# 🎬 Real-Time Cold-Start Recommender

A production-style **hybrid recommendation engine** that combines **Collaborative Filtering** (LightFM) and **Content-Based Filtering** (TF-IDF), with **real-time Redis profile updates** on every click event. Served via **FastAPI**, demoed in **Streamlit**, and fully containerised with **Docker**.


---

## 🧠 What Is the Cold-Start Problem?

When a new user arrives with zero interaction history, traditional collaborative filters (which rely on past behaviour) have nothing to work with. This is the **cold-start problem**.

**This project solves it with a three-tier adaptive strategy:**

| User State | Strategy | Signals Used |
|---|---|---|
| 0 clicks (brand new) | Popularity fallback | Global click trends |
| 1–2 clicks (session active) | Content-based | TF-IDF similarity to clicked items |
| 3+ interactions (returning) | Full hybrid | CF (50%) + Content (30%) + Popularity (20%) |

Every click **immediately** updates the user's Redis profile, so the next recommendation request reflects the new preference — no retraining needed.

---

## 🏗 Architecture

```
                         ┌───────────────────────────────────────────┐
                         │           FastAPI Application             │
                         │                                           │
  GET /recommend ───────►│  HybridRecommender                        │
                         │    ├── CollaborativeRecommender (LightFM) │
                         │    ├── ContentRecommender (TF-IDF)        │
                         │    └── PopularityFallback                 │
                         │                                           │
  POST /events/click ───►│  EventService                             │
                         │    ├── ProfileUpdater ──► Redis           │
                         │    └── Interaction log ──► SQLite         │
                         |                                           | 
                         └───────────────────────────────────────────┘
                                              │
                           ┌──────────────────┴──────────────────┐
                           │                                     │
                      ┌────▼─────┐                      ┌────────▼────────┐
                      │  Redis   │                      │   SQLite        │
                      │          │                      │                 │
                      │ Profiles │                      │  Items          │
                      │ Clicks   │                      │  Interactions   │
                      │ Rec cache│                      │  (for retrain)  │
                      │ Trending │                      └─────────────────┘
                      └──────────┘
```

### Redis Key Schema

| Key | Type | TTL | Purpose |
|---|---|---|---|
| `user:profile:{id}` | String (JSON) | 30 min | Genre affinity + interaction count |
| `user:clicks:{id}` | List | 30 min | Ordered recent click history (max 50) |
| `recs:cache:{id}` | String (JSON) | 5 min | Cached recommendation result |
| `trending:global` | Sorted Set | — | Real-time click count per item |
| `item:meta:{id}` | String (JSON) | — | Item metadata cache |

---

## 🚀 Quick Start (Local)

> 💡 **Easiest option for all platforms:** Use [Docker](#-docker-recommended) — it handles Redis, the API, and the Streamlit UI in one command with no manual installation required.

### Prerequisites

| Tool | Windows Download | macOS |
|---|---|---|
| Python 3.11+ | [python.org/downloads](https://www.python.org/downloads/) | `brew install python` |
| Git | [git-scm.com/downloads](https://git-scm.com/downloads) | `brew install git` |
| Redis | See Step 1 below | `brew install redis` |

---

### 🪟 Windows Setup

#### Step 1 — Install Redis

Redis has no official native Windows build. Choose one of these options:

**Option A — Windows Subsystem for Linux (WSL)**

Open **PowerShell as Administrator** and run:

```powershell
wsl --install
```

Restart your computer, then open the new **Ubuntu** app and run:

```bash
sudo apt-get update && sudo apt-get install redis-server -y
sudo service redis-server start

# Confirm it's working
redis-cli ping
# Expected: PONG
```

Leave the Ubuntu window open. Redis will run there in the background.

**Option B — Docker Desktop (Redis as a container)**

1. Install [Docker Desktop for Windows](https://www.docker.com/products/docker-desktop/)
2. Start Docker Desktop, then open PowerShell and run:

```powershell
docker run -d -p 6379:6379 --name redis redis:7-alpine

# Confirm it's working
docker exec redis redis-cli ping
# Expected: PONG
```

**Option C — Memurai (native Windows)**

Download the free Community edition from [memurai.com](https://www.memurai.com/). It installs as a Windows service and is fully compatible with this project. No further configuration needed.

---

#### Step 2 — Clone and Set Up the Project

Open **PowerShell** or **Command Prompt**:

```powershell
# Clone the repository
git clone https://github.com/{my_youruser_name}/realtime-coldstart-recommender

cd realtime-coldstart-recommender

# Create a virtual environment
python -m venv venv

# Activate it
venv\Scripts\activate
```

> ⚠️ If you see a red "script execution" error when activating, run this first:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> Then try `venv\Scripts\activate` again.

After activation, your prompt will show `(venv)` at the start. Now install dependencies:

```powershell
pip install -r requirements.txt

# Copy the environment config
copy .env.example .env
```

Open `.env` in Notepad or VS Code. The default values work for local development — no changes needed.

---

#### Step 3 — Run the Application

You need **two terminal windows**, both with the virtual environment activated.

**Terminal 1 — Start the API:**

```powershell
venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```

Wait until you see:
```
INFO:     Application startup complete.
```

**Terminal 2 — Start the Streamlit UI:**

```powershell
venv\Scripts\activate
streamlit run streamlit_app\app.py
```

Your browser should open automatically to http://localhost:8501. If it doesn't, open it manually.

---

#### Step 4 — Verify It Works

Open a third PowerShell window (activate the venv) and test the API:

```powershell
# Health check — should return {"status":"ok",...}
curl http://localhost:8000/health

# Cold-start recommendations for a new user
curl http://localhost:8000/recommend/999

# Record a click — this updates the user profile in real time
curl -X POST http://localhost:8000/events/click `
  -H "Content-Type: application/json" `
  -d '{"user_id": 999, "item_id": 2}'

# Fetch recommendations again — strategy should now be content-based
curl http://localhost:8000/recommend/999
```

> 💡 If `curl` is not recognised, use the **Swagger UI** instead: open http://localhost:8000/docs in your browser. It lets you call every endpoint interactively with no extra tools.

---

### 🍎 macOS Setup

#### Step 1 — Install Redis

```bash
# Install Homebrew if you don't have it
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install and start Redis
brew install redis
brew services start redis

# Confirm it's running
redis-cli ping
# Expected: PONG
```

#### Step 2 — Clone and Set Up

```bash
git clone https://github.com/yourusername/realtime-coldstart-recommender
cd realtime-coldstart-recommender

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

#### Step 3 — Run

Open two separate terminal tabs:

```bash
# Tab 1 — API
uvicorn app.main:app --reload --port 8000

# Tab 2 — Streamlit UI
streamlit run streamlit_app/app.py
```

---

### 🌐 Access Points (All Platforms)

| Service | URL | Notes |
|---|---|---|
| **Streamlit Demo** | http://localhost:8501 | Click movies and watch recommendations update live |
| **Swagger API Docs** | http://localhost:8000/docs | Test all endpoints interactively in the browser |
| **ReDoc** | http://localhost:8000/redoc | Clean API reference documentation |

---

## 🐳 Docker (Recommended)

The easiest way to run the full stack on **any platform** — no Redis installation, no environment setup.

**Prerequisite:** Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (free for personal use).

```powershell
# Windows (PowerShell) — or Terminal on macOS/Linux
docker-compose up --build
```

Docker will automatically start Redis, the FastAPI server, and the Streamlit UI.

| Service | URL |
|---|---|
| Streamlit Demo | http://localhost:8501 |
| FastAPI + Swagger | http://localhost:8000/docs |
| Redis | localhost:6379 |

**Stop everything:**
```powershell
docker-compose down
```

**Stop and wipe all saved data:**
```powershell
docker-compose down -v
```

> ✅ This is the recommended path for Windows users who want to skip the Redis WSL/Memurai setup.

---

## 🔗 Example API Requests

### 🪟 Windows — PowerShell

> Note: PowerShell uses a backtick `` ` `` for line continuation (not `\`).

```powershell
# Health check
curl http://localhost:8000/health

# Cold-start recommendations (no history)
curl http://localhost:8000/recommend/999

# Returning user (has seeded interactions)
curl http://localhost:8000/recommend/1

# Record a click — updates Redis profile immediately
curl -X POST http://localhost:8000/events/click `
  -H "Content-Type: application/json" `
  -d '{"user_id": 999, "item_id": 2, "context": "home"}'

# Send a second click
curl -X POST http://localhost:8000/events/click `
  -H "Content-Type: application/json" `
  -d '{"user_id": 999, "item_id": 5}'

# Recommendations now reflect both clicks
curl http://localhost:8000/recommend/999

# Item details
curl http://localhost:8000/items/1

# Trending items
curl "http://localhost:8000/trending?limit=5"
```

### 🍎 macOS / Linux — Terminal

```bash
# Health check
curl http://localhost:8000/health

# Cold-start recommendations
curl http://localhost:8000/recommend/999

# Record a click event
curl -X POST http://localhost:8000/events/click \
  -H "Content-Type: application/json" \
  -d '{"user_id": 999, "item_id": 2, "context": "home"}'

# Updated recommendations after click
curl http://localhost:8000/recommend/999

# Trending items
curl "http://localhost:8000/trending?limit=5"
```

---

## 📁 Project Structure

```
realtime-coldstart-recommender/
│
├── app/
│   ├── main.py                           # FastAPI app + model loading at startup
│   ├── api/
│   │   ├── routes_recommend.py           # GET /recommend/{user_id}
│   │   ├── routes_events.py              # POST /events/click
│   │   ├── routes_health.py              # GET /health
│   │   └── routes_items.py               # GET /items/{id}, GET /trending
│   ├── core/ 
│   │   ├── config.py                     # Pydantic settings (env vars)
│   │   ├── redis_client.py               # Shared Redis connection
│   │   └── logging.py                    # Centralised logging setup
│   ├── models/ 
│   │   ├── schemas.py                    # Pydantic request/response models
│   │   └── domain.py                     # Internal dataclasses (UserProfile, ScoredItem)
│   ├── services/ 
│   │   ├── content_recommender.py        # TF-IDF + cosine similarity
│   │   ├── collaborative_recommender.py  # LightFM WARP
│   │   ├── hybrid_recommender.py         # Score blending + strategy selection
│   │   ├── profile_updater.py            # Real-time Redis profile updates
│   │   ├── cache_service.py              # Redis key management
│   │   └── event_service.py              # Click event orchestration
│   ├── db/
│   │   ├── database.py                   # SQLAlchemy setup + ORM models
│   │   ├── queries.py                    # DB query helpers
│   │   └── seed.py                       # Sample data (50 movies, interactions)
│   └── utils/
│       ├── helpers.py                    # Genre vectors, score normalisation
│       └── constants.py                  # Redis key templates, thresholds
│
├── streamlit_app/app.py                  # Interactive demo UI
├── scripts/
│   ├── train_models.py                   # Offline model retraining
│   ├── simulate_events.py                # Traffic simulation
│   ├── preprocess_data.py                # MovieLens data preprocessing
│   └── load_sample_data.py               # DB seeding helper
├── tests/
│   ├── test_api.py                       # Integration tests (TestClient)
│   ├── test_recommenders.py              # Unit tests for recommenders
│   └── test_profile_updates.py           # Unit tests for profile updater
├── notebooks/experimentation.ipynb       # Interactive exploration
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── README.md
└── architecture.md
```

---

## 🧪 Running Tests

**🪟 Windows:**
```powershell
venv\Scripts\activate
pytest tests\ -v

# Individual files
pytest tests\test_recommenders.py -v
pytest tests\test_profile_updates.py -v
pytest tests\test_api.py -v
```

**🍎 macOS / Linux:**
```bash
source venv/bin/activate
pytest tests/ -v

# Individual files
pytest tests/test_recommenders.py -v
pytest tests/test_profile_updates.py -v
pytest tests/test_api.py -v
```

---

## ⚙️ Configuration

All settings live in your `.env` file (created by copying `.env.example`).

| Variable | Default | Description |
|---|---|---|
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection string |
| `DATABASE_URL` | `sqlite:///./data/recommender.db` | DB connection string |
| `CACHE_TTL_SECONDS` | `300` | Recommendation cache expiry (5 min) |
| `SESSION_TTL_SECONDS` | `1800` | User session expiry (30 min) |
| `TOP_K_RECOMMENDATIONS` | `10` | Default recommendations per request |
| `COLLAB_WEIGHT` | `0.5` | Collaborative filtering blend weight |
| `CONTENT_WEIGHT` | `0.3` | Content-based blend weight |
| `POPULARITY_WEIGHT` | `0.2` | Popularity blend weight |

> 💡 If you used **WSL**, **Memurai**, or **Docker** for Redis, the default `REDIS_URL` works without any changes.

---

## 🔄 Retraining Models

The collaborative model is trained offline. After accumulating new click data, retrain with:

**🪟 Windows:**
```powershell
python scripts\train_models.py
```

**🍎 macOS / Linux:**
```bash
python scripts/train_models.py
```

Simulate traffic before retraining:

**🪟 Windows:**
```powershell
python scripts\simulate_events.py --users 20 --events 200
```

**🍎 macOS / Linux:**
```bash
python scripts/simulate_events.py --users 20 --events 200
```

---

## 🔮 Future Improvements

| Enhancement | Impact |
|---|---|
| **Kafka click stream** | Replace HTTP events with async message queue |
| **Vector DB (Qdrant/Pinecone)** | Replace TF-IDF cosine search with ANN for scale |
| **Sentence-transformers** | Richer item embeddings from overview text |
| **Online LightFM updates** | Incremental model updates without full retraining |
| **A/B testing framework** | Shadow-score strategies and compare CTR |
| **Feature store** | Add user demographics, device, time-of-day signals |
| **PostgreSQL** | Replace SQLite for concurrent write workloads |
| **Pre-computation** | Batch-precompute recs for top 10% active users |

---

