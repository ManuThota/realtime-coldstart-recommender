"""
Streamlit Demo: Click movies and watch recommendations update in real time.

Run: streamlit run streamlit_app/app.py
Requires the FastAPI server to be running on localhost:8000.
"""

import os
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="🎬 Cold-Start Recommender",
    page_icon="🎬",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar: user controls
# ---------------------------------------------------------------------------
st.sidebar.title("⚙️ Controls")
user_id = st.sidebar.number_input(
    "Your User ID",
    min_value=1,
    max_value=9999,
    value=999,
    help="Use IDs 1–10 to test returning users, 999 for a cold-start demo.",
)

st.sidebar.markdown("---")
st.sidebar.caption(
    "**How it works:**\n\n"
    "1. New users get popularity-based picks.\n"
    "2. After your first click, content-based filtering activates.\n"
    "3. After 3+ clicks, collaborative filtering kicks in.\n"
    "4. Recommendations refresh instantly after each click!"
)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("🎬 Real-Time Cold-Start Recommender")
st.caption(
    f"Logged in as **User {user_id}** · "
    "Click any movie to update your taste profile instantly."
)

# ---------------------------------------------------------------------------
# Health check banner
# ---------------------------------------------------------------------------
try:
    health = requests.get(f"{API_URL}/health", timeout=3).json()
    redis_ok = health.get("redis") == "ok"
    models_ok = health.get("models_loaded", False)
    col1, col2, col3 = st.columns(3)
    col1.metric("API", "✅ Online")
    col2.metric("Redis", "✅ Connected" if redis_ok else "❌ Down")
    col3.metric("Models", "✅ Loaded" if models_ok else "⏳ Loading")
except Exception:
    st.error("⚠️ Cannot reach the API at " + API_URL + ". Is it running?")
    st.stop()

st.divider()

# ---------------------------------------------------------------------------
# Helper: post a click event
# ---------------------------------------------------------------------------
def post_click(uid: int, iid: int) -> bool:
    try:
        resp = requests.post(
            f"{API_URL}/events/click",
            json={"user_id": uid, "item_id": iid},
            timeout=3,
        )
        return resp.status_code == 200
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Trending section
# ---------------------------------------------------------------------------
st.subheader("🔥 Trending Now")
st.caption("Real-time rankings based on recent click activity.")

try:
    trend_data = requests.get(f"{API_URL}/trending?limit=10", timeout=3).json()
    trending = trend_data.get("items", [])
    if trending:
        cols = st.columns(5)
        for idx, movie in enumerate(trending[:10]):
            with cols[idx % 5]:
                with st.container(border=True):
                    st.markdown(f"**{movie['title']}**")
                    st.caption(movie["genres"].replace("|", " · "))
                    score_pct = int(movie.get("popularity_score", 0) * 100)
                    st.progress(score_pct, text=f"{score_pct}% popular")
                    if st.button("👆 Click", key=f"trend_{movie['item_id']}_{idx}"):
                        if post_click(user_id, movie["item_id"]):
                            st.toast(f"Clicked '{movie['title']}'!", icon="✅")
                            st.rerun()
    else:
        st.info("No trending data yet — click some movies to seed it!")
except Exception as e:
    st.warning(f"Could not load trending: {e}")

st.divider()

# ---------------------------------------------------------------------------
# Recommendations section
# ---------------------------------------------------------------------------
st.subheader(f"✨ Your Recommendations (User {user_id})")

try:
    rec_resp = requests.get(
        f"{API_URL}/recommend/{user_id}?top_k=8", timeout=5
    )
    data = rec_resp.json()
    strategy = data.get("strategy", "unknown")
    session_influenced = data.get("session_influenced", False)
    recs = data.get("recommendations", [])

    # Strategy badge
    badge_color = {
        "hybrid": "🟢",
        "cold_start_content": "🟡",
        "cold_start_popularity": "🔴",
        "cached": "🔵",
    }.get(strategy, "⚪")

    st.caption(
        f"{badge_color} Strategy: **{strategy}** · "
        f"Session influenced: {'Yes' if session_influenced else 'No'}"
    )

    if not recs:
        st.info(
            "No personalised recommendations yet. "
            "Click some movies above to get started!"
        )
    else:
        cols = st.columns(4)
        for idx, rec in enumerate(recs):
            with cols[idx % 4]:
                with st.container(border=True):
                    score_pct = int(rec["score"] * 100)
                    st.markdown(f"**{rec['title']}**")
                    st.caption(rec["genres"].replace("|", " · "))
                    st.progress(score_pct, text=f"Match: {score_pct}%")
                    st.caption(f"💡 _{rec['reason']}_")
                    if st.button("👆 Click", key=f"rec_{rec['item_id']}_{idx}"):
                        if post_click(user_id, rec["item_id"]):
                            st.toast(f"Clicked '{rec['title']}'!", icon="✅")
                            st.rerun()

except Exception as e:
    st.error(f"Could not fetch recommendations: {e}")

st.divider()

# ---------------------------------------------------------------------------
# Debug panel (expandable)
# ---------------------------------------------------------------------------
with st.expander("🔍 Debug: View raw API response"):
    try:
        raw = requests.get(
            f"{API_URL}/recommend/{user_id}?top_k=8", timeout=5
        ).json()
        st.json(raw)
    except Exception as e:
        st.error(str(e))
