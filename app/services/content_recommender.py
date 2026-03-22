"""
Content-Based Filtering using TF-IDF on item metadata.

How it works:
1. Build a TF-IDF matrix from each item's combined text (title + genres + tags + overview).
2. For a target item (or a list of liked items), compute cosine similarity against all items.
3. Return the top-K most similar items.

This handles cold-start users perfectly: we only need to know what they clicked,
not their historical interaction matrix.
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from scipy.sparse import csr_matrix
from app.core.logging import get_logger

logger = get_logger(__name__)


class ContentRecommender:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),
            stop_words="english",
        )
        self.tfidf_matrix: csr_matrix | None = None
        self.item_ids: list[int] = []
        self.item_index: dict[int, int] = {}  # item_id -> row index
        self._fitted = False

    def fit(self, items: list[dict]) -> None:
        """
        items: list of dicts with keys: id, title, genres, tags, overview
        Combines all text fields into a single document per item.
        """
        if not items:
            logger.warning("ContentRecommender.fit() called with empty item list.")
            return

        self.item_ids = [item["id"] for item in items]
        self.item_index = {item_id: idx for idx, item_id in enumerate(self.item_ids)}

        # Combine fields into a single rich text document
        documents = []
        for item in items:
            text = " ".join([
                item.get("title", ""),
                # Repeat genres to give them higher weight
                item.get("genres", "").replace("|", " ") * 3,
                item.get("tags", "").replace("|", " "),
                item.get("overview", ""),
            ])
            documents.append(text.lower())

        self.tfidf_matrix = self.vectorizer.fit_transform(documents)
        self._fitted = True
        logger.info(
            "ContentRecommender fitted on %d items, vocab size=%d",
            len(items),
            len(self.vectorizer.vocabulary_),
        )

    def get_similar_items(
        self,
        liked_item_ids: list[int],
        top_k: int = 10,
        exclude_ids: set[int] | None = None,
    ) -> dict[int, float]:
        """
        Given a list of item IDs the user liked, return a dict of
        {item_id: similarity_score} for the most similar other items.

        Scores are the mean cosine similarity across all liked items.
        """
        if not self._fitted or self.tfidf_matrix is None:
            logger.warning("ContentRecommender called before fit().")
            return {}

        exclude = exclude_ids or set()
        # Filter to known items
        valid_ids = [i for i in liked_item_ids if i in self.item_index]
        if not valid_ids:
            return {}

        # Mean vector of liked items
        indices = [self.item_index[i] for i in valid_ids]
        liked_matrix = self.tfidf_matrix[indices]
        # .mean() on a sparse matrix returns np.matrix; convert to array for sklearn
        mean_vector = np.asarray(liked_matrix.mean(axis=0))  # shape: (1, vocab)

        # Cosine similarity against all items
        sims = cosine_similarity(mean_vector, self.tfidf_matrix)[0]

        # Build result dict, excluding liked and excluded items
        excluded_indices = {self.item_index[i] for i in valid_ids}
        excluded_indices |= {self.item_index[i] for i in exclude if i in self.item_index}

        scores: dict[int, float] = {}
        for idx, score in enumerate(sims):
            if idx not in excluded_indices:
                scores[self.item_ids[idx]] = float(score)

        # Return top-K
        sorted_items = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_items[:top_k])

    def get_similar_to_single(
        self, item_id: int, top_k: int = 10, exclude_ids: set[int] | None = None
    ) -> dict[int, float]:
        return self.get_similar_items([item_id], top_k=top_k, exclude_ids=exclude_ids)
