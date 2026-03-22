"""
Hybrid Recommender: blends Collaborative, Content-Based, Popularity, and Session signals.

Strategy decision tree:
  ┌─ User has CF model coverage AND enough history?
  │     YES → Collaborative (0.5) + Content (0.3) + Popularity (0.2)
  │     NO  → Cold-start path
  │           └─ User has recent clicks in session?
  │                 YES → Content-Based (0.6) + Popularity (0.4)
  │                 NO  → Pure Popularity fallback

Session boost: the most-recently-clicked item always gets a content-similarity
bonus added on top of the blended score. This makes recommendations feel
immediately responsive without retraining.
"""

import numpy as np
from app.core.logging import get_logger
from app.core.config import get_settings
from app.models.domain import ScoredItem, UserProfile
from app.services.content_recommender import ContentRecommender
from app.services.collaborative_recommender import CollaborativeRecommender
from app.utils.helpers import normalise_scores
from app.utils.constants import COLD_START_THRESHOLD

logger = get_logger(__name__)
settings = get_settings()


class HybridRecommender:
    def __init__(
        self,
        content_rec: ContentRecommender,
        collab_rec: CollaborativeRecommender,
        item_lookup: dict[int, dict],         # item_id -> item metadata dict
        popularity_scores: dict[int, float],  # item_id -> pre-computed score
    ):
        self.content = content_rec
        self.collab = collab_rec
        self.item_lookup = item_lookup
        self.popularity_scores = popularity_scores

    def recommend(
        self,
        profile: UserProfile,
        top_k: int | None = None,
    ) -> tuple[list[ScoredItem], str]:
        """
        Returns (list[ScoredItem], strategy_name).
        Strategy names: 'cold_start_popularity', 'cold_start_content', 'hybrid'
        """
        k = top_k or settings.TOP_K_RECOMMENDATIONS
        exclude = set(profile.recent_clicks)
        is_cold = profile.is_cold_start or profile.total_interactions < COLD_START_THRESHOLD

        # --- Step 1: Gather component scores ---
        collab_scores: dict[int, float] = {}
        content_scores: dict[int, float] = {}

        if not is_cold and self.collab.is_ready:
            collab_scores = self.collab.get_recommendations(
                profile.user_id, top_k=k * 3, exclude_ids=exclude
            )

        if profile.recent_clicks:
            content_scores = self.content.get_similar_items(
                profile.recent_clicks[:10],  # Use most recent 10 clicks
                top_k=k * 3,
                exclude_ids=exclude,
            )

        # --- Step 2: Choose blend weights based on strategy ---
        if collab_scores and content_scores:
            strategy = "hybrid"
            w_collab = settings.COLLAB_WEIGHT
            w_content = settings.CONTENT_WEIGHT
            w_pop = settings.POPULARITY_WEIGHT
        elif content_scores:
            strategy = "cold_start_content"
            w_collab, w_content, w_pop = 0.0, 0.6, 0.4
        else:
            strategy = "cold_start_popularity"
            w_collab, w_content, w_pop = 0.0, 0.0, 1.0

        # --- Step 3: Normalise each signal to [0, 1] ---
        norm_collab = normalise_scores(collab_scores)
        norm_content = normalise_scores(content_scores)
        norm_pop = normalise_scores(
            {iid: score for iid, score in self.popularity_scores.items()
             if iid not in exclude}
        )

        # --- Step 4: Collect all candidate item IDs ---
        all_candidates: set[int] = (
            set(norm_collab) | set(norm_content) | set(norm_pop)
        )

        # --- Step 5: Compute blended scores ---
        blended: dict[int, float] = {}
        for item_id in all_candidates:
            score = (
                w_collab * norm_collab.get(item_id, 0.0)
                + w_content * norm_content.get(item_id, 0.0)
                + w_pop * norm_pop.get(item_id, 0.0)
            )
            blended[item_id] = round(score, 4)

        # --- Step 6: Session boost from the most recent click ---
        if profile.recent_clicks:
            last_click = profile.recent_clicks[0]
            session_boost = self.content.get_similar_to_single(
                last_click, top_k=k, exclude_ids=exclude
            )
            norm_boost = normalise_scores(session_boost)
            for item_id, boost in norm_boost.items():
                blended[item_id] = blended.get(item_id, 0.0) + 0.1 * boost

        # --- Step 7: Sort, take top-K, build ScoredItems ---
        sorted_items = sorted(blended.items(), key=lambda x: x[1], reverse=True)[:k]

        results: list[ScoredItem] = []
        for item_id, score in sorted_items:
            meta = self.item_lookup.get(item_id)
            if meta is None:
                continue
            reason = self._build_reason(item_id, strategy, norm_collab, norm_content)
            results.append(ScoredItem(
                item_id=item_id,
                title=meta["title"],
                genres=meta["genres"],
                score=min(score, 1.0),
                reason=reason,
                tags=meta.get("tags"),
                overview=meta.get("overview"),
            ))

        logger.debug(
            "Hybrid recommend: user=%d strategy=%s n=%d",
            profile.user_id, strategy, len(results),
        )
        return results, strategy

    def _build_reason(
        self,
        item_id: int,
        strategy: str,
        collab: dict[int, float],
        content: dict[int, float],
    ) -> str:
        if strategy == "cold_start_popularity":
            return "Trending now"
        if strategy == "cold_start_content":
            return "Similar to your recent watch"
        # hybrid
        c_score = collab.get(item_id, 0)
        t_score = content.get(item_id, 0)
        if c_score >= t_score:
            return "Viewers like you also enjoyed this"
        return "Matches your taste profile"
