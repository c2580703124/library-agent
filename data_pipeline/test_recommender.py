"""Regression checks against the v2 SQLite delivery database."""
import json
import os
import sqlite3
import sys
import unittest
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np

from shared.constants import BOOK_CATEGORIES
from shared.schemas import BookCard

from . import embedding as emb
from .catalog import ROOT
from .recommender import BookSearchEngine


class EngineTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"EMBEDDING_API_KEY": "", "DB_PATH": "data/library.db"})
        env.start()
        self.addCleanup(env.stop)
        self.engine = BookSearchEngine()

    def test_database(self):
        with closing(sqlite3.connect(ROOT / "data/library.db")) as db, \
                closing(sqlite3.connect(":memory:")) as reference:
            doc = (ROOT / "docs/01-data-schema.md").read_text(encoding="utf8")
            reference.executescript(doc.split("```sql\n", 1)[1].split("```", 1)[0])
            schema = "SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name"
            self.assertEqual(db.execute(schema).fetchall(), reference.execute(schema).fetchall())
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(tables - {"sqlite_sequence"}, {"books", "book_reviews", "book_similarities",
                             "als_recommendations", "users", "user_shelf", "search_history", "chat_messages"})
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM books").fetchone(), (2025,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM book_reviews").fetchone(), (6628,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM book_similarities").fetchone(), (12150,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM als_recommendations").fetchone(), (150000,))
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM books WHERE weighted_score NOT BETWEEN 1 AND 5 "
                "OR rating NOT BETWEEN 0 AND 5 OR TRIM(summary) = '' OR TRIM(source_url) = ''"
            ).fetchone(), (0,))
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM (SELECT book_id FROM book_similarities GROUP BY book_id "
                "HAVING COUNT(*) = 6 AND MAX(similarity) = 0)"
            ).fetchone(), (100,))
            self.assertEqual(db.execute(
                "SELECT COUNT(*) FROM (SELECT dataset_user_id FROM als_recommendations "
                "GROUP BY dataset_user_id HAVING COUNT(*) <> 30 OR COUNT(DISTINCT rank_pos) <> 30 "
                "OR MIN(rank_pos) <> 1 OR MAX(rank_pos) <> 30)"
            ).fetchone(), (0,))
            self.assertEqual(db.execute(
                "SELECT dataset_user_id,COUNT(*) FROM user_shelf JOIN users ON users.id=user_id "
                "WHERE source='seed' GROUP BY users.id ORDER BY users.id"
            ).fetchall(), [(865, 8), (1436, 8), (1262, 8)])
            covers = db.execute("SELECT cover_path FROM books").fetchall()
            self.assertTrue(all((ROOT / "data/recommend" / path).is_file() for path, in covers))

    def test_analytics_agrees_with_database(self):
        analytics = json.loads((ROOT / "data/spark_analytics.json").read_text(encoding="utf8"))
        self.assertEqual(analytics["pure_book_count"], 2025)
        self.assertEqual(analytics["total_ratings"], analytics["train_ratings"] + analytics["test_ratings"])
        self.assertEqual(analytics["excluded_non_book_count"], analytics["total_works"] - 2025)
        metrics = analytics["als_metrics"]
        self.assertEqual(metrics["cold_start_strategy"], "drop")
        self.assertGreater(metrics["evaluated_test_rows"], 0)
        self.assertLessEqual(metrics["evaluated_test_rows"], analytics["test_ratings"])
        self.assertGreaterEqual(metrics["rmse"], metrics["mae"])
        with closing(sqlite3.connect(ROOT / "data/library.db")) as db:
            actual_counts = dict(db.execute("SELECT category,COUNT(*) FROM books GROUP BY category"))
            self.assertEqual({r["category"]: r["count"] for r in analytics["category_distribution"]},
                             {category: actual_counts.get(category, 0) for category in BOOK_CATEGORIES})
            self.assertEqual(analytics["total_reviews"], db.execute("SELECT COUNT(*) FROM book_reviews").fetchone()[0])
            self.assertEqual(analytics["train_ratings"], db.execute("SELECT SUM(rating_count) FROM books").fetchone()[0])
            rated, = db.execute("SELECT COUNT(*) FROM books WHERE rating_count > 0").fetchone()
        self.assertEqual([r["bucket"] for r in analytics["rating_distribution"]],
                         ["4.5-5.0", "4.0-4.4", "3.5-3.9", "3.0-3.4", "<3.0"])
        self.assertEqual(sum(r["count"] for r in analytics["rating_distribution"]), rated)

    def test_keyword_search_and_rankings(self):
        results = self.engine.search_books("Python", category="编程", min_rating=3.5)
        self.assertEqual(self.engine.mode_used, "keyword")
        self.assertTrue(results)
        for book in results:
            BookCard.model_validate(book)
            self.assertIn(book["category"], BOOK_CATEGORIES)
            self.assertEqual(book["category"], "编程")
            self.assertGreaterEqual(book["rating"], 3.5)
            self.assertTrue(book["cover_url"].startswith("/covers/"))
        self.assertEqual(self.engine.search_books("No_Exact_Book_xyz"), [])
        by_author = self.engine.search_books(author="东野圭吾", min_rating=4, mode="keyword")
        self.assertTrue(by_author)
        self.assertTrue(all("东野圭吾" in b["author"] and b["rating"] >= 4 for b in by_author))
        self.assertEqual(self.engine.search_books(author="%"), [])
        self.assertEqual(self.engine.search_books(author="' OR 1=1 --"), [])
        for kind, field in (("weighted","weighted_score"), ("rating","rating"), ("popular","rating_count")):
            scores = [b[field] for b in self.engine.get_rankings(kind, limit=8)]
            self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertNotIn("pyspark", sys.modules)

    def test_recommendation_without_key(self):
        self.assertTrue(self.engine.als_available)
        first = self.engine.recommend_for_user(1, 865, [1], ["Python"], limit=10)
        self.assertEqual(first["strategy"], "als_only")
        self.assertTrue(first["profile_summary"]["has_als_profile"])
        picked = {b["id"] for b in first["books"]}
        more = self.engine.recommend_for_user(1, 865, [1], ["Python"], exclude_ids=picked)
        self.assertTrue(picked.isdisjoint(b["id"] for b in more["books"]))
        self.assertNotIn(1, picked)
        for b in first["books"]:
            BookCard.model_validate(b)
            self.assertTrue(b["reason"])
        self.assertEqual(self.engine.recommend_for_user(1, None, [1], [])["strategy"], "category_keyword")
        self.assertEqual(self.engine.recommend_for_user(1, None, [], [])["strategy"], "cold_start_popular")

    def test_vectors_and_api_failure(self):
        with patch.dict(os.environ, {"EMBEDDING_API_KEY": "local-test-value"}):
            engine = BookSearchEngine()
            self.assertTrue(engine.vectors_loaded)
            self.assertEqual(engine.vector_count, 2025)
            self.assertTrue(np.allclose(np.linalg.norm(engine._vectors, axis=1), 1))
            by_id = json.loads((ROOT / "data/book_id_map.json").read_text(encoding="utf8"))
            self.assertEqual(set(by_id), set(engine._books))
            self.assertEqual(by_id[engine._index[332]], 332)
            with patch.object(emb, "query_vector", return_value=engine._vectors[0]):
                self.assertTrue(engine.search_books("Python"))
                self.assertEqual(engine.mode_used, "hybrid")
                self.assertEqual(engine.recommend_for_user(1, 865, [1], ["Python"])["strategy"],
                                 "als_vector_hybrid")
                self.assertEqual(engine.recommend_for_user(1, None, [1], ["Python"])["strategy"],
                                 "vector_category")
            with patch.object(emb, "query_vector", side_effect=httpx.ReadTimeout("offline")):
                self.assertTrue(engine.search_books("Python"))
                self.assertEqual(engine.mode_used, "keyword")
                self.assertEqual(engine._interest([1], ["Python"])[1], "与你的书架主题相近")
                self.assertEqual(engine.recommend_for_user(1, 865, [], ["Python"])["strategy"], "als_only")

    def test_missing_vectors_and_missing_als(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.db"
            with (
                closing(sqlite3.connect(ROOT / "data/library.db")) as original,
                closing(sqlite3.connect(path)) as copy,
            ):
                original.backup(copy)
                copy.execute("DROP TABLE als_recommendations")
                copy.commit()
            with patch.dict(os.environ, {"EMBEDDING_API_KEY": "local-test-value"}):
                engine = BookSearchEngine(db_path=str(path), vectors_path=str(path.with_suffix(".npy")))
            self.assertFalse(engine.als_available)
            self.assertFalse(engine.vectors_loaded)
            self.assertTrue(engine.search_books("Python"))
            self.assertEqual(engine.recommend_for_user(1, 865, [], [])["strategy"], "cold_start_popular")
