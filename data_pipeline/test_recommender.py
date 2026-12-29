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
from .detail_tags import TAG_ALIASES, DetailTagIndex, canonical_tag, normalize_tag, phrase_matches
from .standard_topics import RULES, match_topics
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
        self.assertEqual(self.engine.recommend_for_user(1, None, [1], [])["strategy"], "als_only")
        self.assertEqual(self.engine.recommend_for_user(1, None, [], [])["strategy"], "cold_start_popular")

    def test_recall_candidates_used_with_original_interface(self):
        index = self.engine._candidates
        self.assertIsNotNone(index)
        self.assertEqual(len(index.users), 5000)
        implicit, coread = index.for_user(865, [1])
        self.assertTrue(implicit)
        self.assertTrue(coread)
        new_implicit, new_coread = index.for_user(None, [1])
        self.assertFalse(new_implicit)
        self.assertTrue(new_coread)
        result = self.engine.recommend_for_user(1, 865, [1], [], limit=20)
        ids = {book["id"] for book in result["books"]}
        self.assertEqual(len(ids), 20)
        self.assertTrue(ids <= (implicit.keys() | coread.keys()) - {1})
        self.assertTrue(result["profile_summary"]["has_als_profile"])
        self.assertTrue(any("读者" in book["reason"] for book in result["books"]))

    def test_detail_tags_do_not_replace_public_fields(self):
        engine = self.engine
        index = engine._detail_tags
        self.assertIsNotNone(index)
        self.assertEqual(len(index.by_book), 2025)
        seed = next(b for b in engine.search_books("三体", mode="keyword") if b["title"] == "三体")
        self.assertEqual(seed["id"], 332)
        self.assertEqual(seed["category"], "中国文学")
        self.assertNotIn("tags", seed)
        self.assertIn("硬科幻", index.by_book[seed["id"]])
        scores = index.scores([seed["id"]], ["硬科幻"])
        for work_id in (333, 334):
            self.assertEqual(scores[work_id][1], "硬科幻")
            self.assertGreater(scores[work_id][0], scores[1413][0])
        nautical = next(b for b in engine.search_books("海底两万里", mode="keyword")
                        if b["title"] == "海底两万里")
        self.assertGreater(scores[nautical["id"]][0], 0.)
        with patch.object(engine._candidates, "fold_in", return_value={}):
            result = engine.recommend_for_user(1, None, [seed["id"]], ["硬科幻"], limit=5)
        self.assertEqual(result["profile_summary"]["top_categories"], ["中国文学"])
        self.assertTrue(all("tags" not in b and b["id"] != seed["id"] for b in result["books"]))
        self.assertTrue(any("硬科幻" in b["reason"] for b in result["books"]))

    def test_tag_aliases_preserve_distinct_concepts(self):
        index = self.engine._detail_tags
        for left, right in [
            ("硬科幻", "软科幻"), ("本格推理", "变格推理"), ("C++", "C语言"),
            ("微观经济", "宏观经济"), ("一战背景", "二战背景"), ("友情", "亲情"),
            ("西方哲学", "东方哲学"), ("无监督学习", "监督学习"),
            ("非理性决策", "理性决策"), ("现代主义", "现实主义"),
        ]:
            a, b = (normalize_tag(canonical_tag(t)) for t in (left, right))
            self.assertNotEqual(a, b)
            self.assertTrue(index.by_tag.get(a), a)
            self.assertTrue(index.by_tag.get(b), b)
        self.assertTrue(all(3 <= len(tags) <= 5 for tags in index.by_book.values()))
        for alias, target in TAG_ALIASES.items():
            self.assertEqual(canonical_tag(alias), target)
            self.assertEqual(canonical_tag(target), target)
        self.assertEqual(index.scores([], ["校园青春"]), index.scores([], ["青春校园"]))
        for label in ("无监督学习", "非理性决策", "反乌托邦"):
            self.assertFalse(phrase_matches(label[1:], label))
            self.assertTrue(phrase_matches(label, label))
        self.assertNotIn(958, index.scores([], ["非理性决策"]))

    def test_topic_fallback_respects_subgenres(self):
        index = self.engine._detail_tags
        self.assertIn("软科幻", index.by_book[1125])
        self.assertNotIn("硬科幻", index.by_book[1125])
        for shelf, queries in [([332], []), ([], ["硬科幻"]), ([332], ["硬科幻"])]:
            scores = index.scores(shelf, queries)
            self.assertNotIn(1125, scores)
            self.assertEqual(scores[333][1], "硬科幻")
            self.assertGreater(scores[333][0], scores[1413][0])
            self.assertGreater(scores[1413][0], 0)
        self.assertNotIn(332, index.scores([1125], ["软科幻"]))
        self.assertTrue({1125, 332} <= index.scores([], ["科幻"]).keys())
        self.assertNotIn(442, index.scores([], ["本格推理"]))

    def test_standard_topic_coverage_and_separation(self):
        index = self.engine._detail_tags
        self.assertEqual(set(index.standard), set(self.engine._books))
        self.assertTrue(all(index.standard.values()))
        self.assertEqual(set(index.by_standard), set(RULES))
        self.assertTrue(all(len(ids) > 1 for ids in index.by_standard.values()))
        self.assertEqual(set(index.standard[332]), {"科幻小说", "宇宙探索", "未来科技"})
        self.assertNotIn("科幻小说", index.standard[1399])
        self.assertNotIn("宇宙探索", index.standard[538])
        self.assertNotIn("战争与和平", index.standard[334])
        self.assertNotIn("Java开发", match_topics("javascript"))
        self.assertIn("Web前端", match_topics("javascript"))
        self.assertNotIn(1125, index.scores([], ["硬科幻"]))
        self.assertNotIn(445, index.scores([], ["反乌托邦"]))
        self.assertNotIn(1854, index.scores([], ["东方哲学"]))
        self.assertIn(742, index.scores([332], ["硬科幻"]))
        self.assertNotIn(742, index.legacy_scores([332], ["硬科幻"]))

    def test_multiple_signals_score_more_and_duplicates_do_not_vote(self):
        raw = {"1": ["硬科幻", "外星文明", "未来科技"],
               "2": ["硬科幻", "宇宙文明", "面壁计划"],
               "3": ["硬科幻", "外星文明", "面壁计划"],
               "4": ["硬科幻", "人物刻画", "面壁计划"],
               "5": ["校园生活", "初恋", "青春成长"]}
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tags.json"
            path.write_text(json.dumps({"model": "deepseek-flash", "tags": raw}), encoding="utf8")
            index = DetailTagIndex(path, range(1, 6))
        shelf = index.scores([1], [])
        self.assertGreater(shelf[3][0], shelf[2][0])  # additional fine label, same topics
        self.assertGreater(shelf[2][0], shelf[4][0])  # additional topic, same fine overlap
        self.assertNotIn(5, shelf)
        query = index.scores([], ["外星文明", "硬科幻"])
        self.assertGreater(query[3][0], query[2][0])
        both = index.scores([1, 1], ["硬科幻", "外星文明", "硬科幻"])
        self.assertAlmostEqual(both[3][0], .75 * shelf[3][0] + .25 * query[3][0])
        self.assertTrue(all(0 < value <= 1 for value, label in both.values()))
        self.assertEqual(index.scores([], []), {})

    def test_new_user_als_fold_in_uses_only_the_shelf(self):
        engine = self.engine
        index = engine._candidates
        self.assertTrue(index.fold_in_ready)
        shelf = [332, 1413, 1579]
        blocked = set(shelf) | {333}
        scores = index.fold_in(shelf, blocked)
        self.assertTrue(scores)
        self.assertTrue(set(scores).isdisjoint(blocked))
        self.assertEqual(max(scores.values()), 1.)
        self.assertEqual(index.fold_in([], set()), {})
        self.assertEqual(index.fold_in([999999999], set()), {})
        self.assertEqual(index.fold_in(shelf + [332], blocked), scores)
        self.assertNotEqual(index.fold_in(shelf[:1], blocked), scores)
        before = engine.recommend_for_user(999999, None, [], [])
        with patch.object(index, "fold_in", return_value={}):
            without_factors = engine.recommend_for_user(999999, None, shelf, [], exclude_ids=blocked)
        after = engine.recommend_for_user(999999, None, shelf, [], exclude_ids=blocked)
        self.assertEqual(before["strategy"], "cold_start_popular")
        self.assertEqual(without_factors["strategy"], "category_keyword")
        self.assertEqual(after["strategy"], "als_only")
        self.assertFalse(after["profile_summary"]["has_als_profile"])
        self.assertTrue(all(b["id"] not in blocked for b in after["books"]))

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
                                 "als_vector_hybrid")
                self.assertEqual(engine.recommend_for_user(1, None, [], ["Python"])["strategy"],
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
