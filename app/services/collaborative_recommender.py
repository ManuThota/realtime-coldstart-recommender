"""
Collaborative Filtering using LightFM (hybrid matrix factorisation).

LightFM supports both pure CF and content-aware CF.
Here we use the WARP (Weighted Approximate-Rank Pairwise) loss,
which is well-suited for implicit feedback (clicks, views).

How it works:
1. Build a sparse user-item interaction matrix from stored interactions.
2. Train a LightFM model with WARP loss.
3. For a given user, score all items and return the top-K.

Cold-start: if the user has no interactions, this returns nothing;
the hybrid layer falls back to content-based + popularity.
"""

import numpy as np
from scipy.sparse import csr_matrix
from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    from lightfm import LightFM
    from lightfm.data import Dataset
    LIGHTFM_AVAILABLE = True
except ImportError:
    logger.warning("LightFM not installed. Collaborative filtering disabled.")
    LIGHTFM_AVAILABLE = False


class CollaborativeRecommender:
    def __init__(self, n_components: int = 30, epochs: int = 20):
        self.n_components = n_components
        self.epochs = epochs
        self.model: "LightFM | None" = None
        self.dataset: "Dataset | None" = None
        self.interaction_matrix: csr_matrix | None = None
        self._user_id_map: dict[int, int] = {}   # external user_id -> internal idx
        self._item_id_map: dict[int, int] = {}   # external item_id -> internal idx
        self._rev_item_map: dict[int, int] = {}  # internal idx -> external item_id
        self._fitted = False

    def fit(self, interactions: list[dict]) -> None:
        """
        interactions: list of dicts with keys: user_id, item_id, [weight]
        """
        if not LIGHTFM_AVAILABLE:
            logger.warning("LightFM unavailable — skipping collaborative fit.")
            return

        if not interactions:
            logger.warning("CollaborativeRecommender.fit() called with empty interactions.")
            return

        self.dataset = Dataset()
        user_ids = list({i["user_id"] for i in interactions})
        item_ids = list({i["item_id"] for i in interactions})
        self.dataset.fit(users=user_ids, items=item_ids)

        # Build maps for lookup
        um, im = self.dataset.mapping()
        self._user_id_map = um
        self._item_id_map = im
        self._rev_item_map = {v: k for k, v in im.items()}

        # Build interaction matrix with optional weights
        interaction_tuples = [
            (i["user_id"], i["item_id"], i.get("weight", 1.0))
            for i in interactions
        ]
        self.interaction_matrix, _ = self.dataset.build_interactions(
            [(u, i, w) for u, i, w in interaction_tuples]
        )

        self.model = LightFM(
            no_components=self.n_components,
            loss="warp",
            random_state=42,
        )
        self.model.fit(
            self.interaction_matrix,
            epochs=self.epochs,
            num_threads=2,
            verbose=False,
        )
        self._fitted = True
        logger.info(
            "CollaborativeRecommender trained: %d users, %d items, %d epochs",
            len(user_ids), len(item_ids), self.epochs,
        )

    def get_recommendations(
        self,
        user_id: int,
        top_k: int = 10,
        exclude_ids: set[int] | None = None,
    ) -> dict[int, float]:
        """
        Returns {item_id: score} for the given user.
        Returns empty dict if user is unknown (cold-start fallback in hybrid layer).
        """
        if not self._fitted or self.model is None:
            return {}

        if user_id not in self._user_id_map:
            logger.debug("User %d not in CF model — cold start.", user_id)
            return {}

        internal_user = self._user_id_map[user_id]
        n_items = len(self._item_id_map)

        scores = self.model.predict(
            user_ids=internal_user,
            item_ids=np.arange(n_items),
        )

        exclude = exclude_ids or set()
        result: dict[int, float] = {}
        for internal_idx, score in enumerate(scores):
            ext_id = self._rev_item_map.get(internal_idx)
            if ext_id is not None and ext_id not in exclude:
                result[ext_id] = float(score)

        sorted_items = sorted(result.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_items[:top_k])

    @property
    def is_ready(self) -> bool:
        return self._fitted
