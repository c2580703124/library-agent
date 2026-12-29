"""Read offline candidate lists without importing Spark."""
from pathlib import Path

import numpy as np

CANDIDATES_PATH = "data/recommend_candidates.npz"
USER_LIMIT = 96
ITEM_LIMIT = 32


class CandidateIndex:
    def __init__(self, path: Path, book_ids):
        self._fold_factors = None
        with np.load(path, allow_pickle=False) as archive:
            ids, users = archive["book_ids"], archive["user_ids"]
            if (not np.issubdtype(ids.dtype, np.integer)
                    or not np.array_equal(ids, sorted(book_ids))):
                raise ValueError("Candidate artifact does not match SQLite work IDs")
            if (users.ndim != 1 or not np.issubdtype(users.dtype, np.integer) or not len(users)
                    or users[0] <= 0 or np.any(users[1:] <= users[:-1])):
                raise ValueError("Invalid candidate user IDs")
            self.implicit = self._read(archive, "implicit", len(users), USER_LIMIT, ids)
            self.coread = self._read(archive, "coread", len(users), USER_LIMIT, ids)
            self.item = self._read(archive, "item", len(ids), ITEM_LIMIT, ids)
            if "als_item_factors" in archive:
                factors = np.asarray(archive["als_item_factors"], dtype=np.float64)
                alpha = float(archive["als_alpha"].item())
                regularization = float(archive["als_reg_param"].item())
                if (factors.ndim != 2 or factors.shape[0] != len(ids) or not factors.shape[1]
                        or not np.isfinite(factors).all() or not np.isfinite([alpha, regularization]).all()
                        or alpha <= 0 or regularization <= 0):
                    raise ValueError("Invalid ALS item factors for fold-in")
                self._fold_factors = factors
                self._fold_ids = ids
                self._fold_trained = np.any(factors != 0, axis=1)
                self._fold_gram = factors.T @ factors
                self._fold_identity = np.eye(factors.shape[1])
                self._fold_alpha = alpha
                self._fold_reg = regularization
        self.users = {int(user): pos for pos, user in enumerate(users)}
        self.books = {int(book): pos for pos, book in enumerate(ids)}

    @staticmethod
    def _read(archive, name, rows, limit, ids):
        books, scores = archive[f"{name}_ids"], archive[f"{name}_scores"]
        if (books.shape != (rows, limit) or books.shape != scores.shape
                or not np.issubdtype(books.dtype, np.integer)
                or not np.isin(books, np.r_[0, ids]).all() or not np.isfinite(scores).all()
                or (scores < 0).any() or (scores > 1).any()
                or not np.array_equal(books == 0, scores == 0)):
            raise ValueError(f"Invalid {name} candidates")
        return books, scores

    @staticmethod
    def _at(index, pos):
        books, values = index
        return {int(book): float(value) for book, value in zip(books[pos], values[pos]) if book}

    def for_user(self, dataset_user_id, shelf):
        pos = self.users.get(dataset_user_id)
        if pos is not None:
            implicit, coread = self._at(self.implicit, pos), self._at(self.coread, pos)
            if coread or implicit:
                return implicit, coread
        neighbors = {}
        for seed in shelf:
            for book, score in self._at(self.item, self.books[seed]).items():
                neighbors[book] = max(neighbors.get(book, 0.), score)
        return {}, neighbors

    @property
    def fold_in_ready(self):
        return self._fold_factors is not None

    def fold_in(self, shelf, excluded):
        """Fit just one user vector with the implicit ALS item factors kept fixed."""
        if not self.fold_in_ready:
            return {}
        observed = [self.books[book] for book in dict.fromkeys(shelf) if book in self.books
                    and self._fold_trained[self.books[book]]]
        if not observed:
            return {}
        positive_factors = self._fold_factors[observed]
        # A saved book counts as one positive interaction (equivalent to star - 3 = 1).
        # Unobserved pairs use implicit ALS's baseline confidence of one and preference of zero.
        normal = (self._fold_gram + self._fold_alpha * (positive_factors.T @ positive_factors)
                  + self._fold_reg * len(observed) * self._fold_identity)
        target = (1 + self._fold_alpha) * positive_factors.sum(axis=0)
        user_factor = np.linalg.solve(normal, target)
        scores = self._fold_factors @ user_factor
        scores[~self._fold_trained] = 0.
        blocked = set(shelf) | set(excluded)
        scores[[self.books[book] for book in blocked if book in self.books]] = 0.
        order = np.argsort(-scores, kind="stable")[:USER_LIMIT]
        peak = scores[order[0]]
        if not np.isfinite(scores).all() or peak <= 1e-8:
            return {}
        return {int(self._fold_ids[pos]): float(scores[pos] / peak) for pos in order if scores[pos] > 0.}
