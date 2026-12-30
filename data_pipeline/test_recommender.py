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

    def test_new_user_sci_fi_search_and_shelf_prioritize_the_theme(self):
        engine = self.engine
        index = engine._detail_tags
        shelf, queries = [332], ["科幻"]
        focus = set(index.by_standard["科幻小说"]) - set(shelf)
        with patch.object(engine, "_confirmed_focus", return_value=("", set())):
            previous = engine.recommend_for_user(999999, None, shelf, queries, limit=12)
        current = engine.recommend_for_user(999999, None, shelf, queries, limit=12)
        ids = [b["id"] for b in current["books"]]
        self.assertEqual(set(ids[:len(focus)]), focus)
        self.assertEqual(len(ids), 12)
        self.assertNotIn(332, ids)
        self.assertEqual(current["strategy"], previous["strategy"])
        self.assertEqual(current["profile_summary"], previous["profile_summary"])
        self.assertEqual([i for i in ids if i not in focus],
                         [b["id"] for b in previous["books"] if b["id"] not in focus][:12-len(focus)])
        self.assertTrue(all("科幻小说" in b["reason"] for b in current["books"][:len(focus)]))
        more = engine.recommend_for_user(999999, None, shelf, queries, limit=12, exclude_ids=set(ids))
        self.assertTrue(set(ids).isdisjoint(b["id"] for b in more["books"]))

        _, hard = engine._confirmed_focus(shelf, "硬科幻")
        self.assertIn(333, hard)
        self.assertNotIn(1125, hard)
        for uid, saved, recent in [
            (865, shelf, queries), (None, [], queries), (None, [1399], queries),
            (None, shelf, ["编程", "科幻"]), (None, shelf, ["不要科幻"]), (None, shelf, []),
            (None, [1399], ["三体"]), (None, shelf, ["不要三体"]), (None, shelf, ["西游记"]),
        ]:
            with patch.object(engine, "_confirmed_focus", return_value=("", set())):
                baseline = engine.recommend_for_user(999999, uid, saved, recent)
            self.assertEqual(engine.recommend_for_user(999999, uid, saved, recent), baseline)

    def test_sci_fi_title_and_related_saved_book_trigger_theme_priority(self):
        engine = self.engine
        sci_fi = set(engine._detail_tags.by_standard["科幻小说"])
        for saved_id in (332, 333):
            with self.subTest(saved_id=saved_id):
                result = engine.recommend_for_user(999999, None, [saved_id], ["三体"], limit=12)
                expected = sci_fi - {saved_id}
                ids = [book["id"] for book in result["books"]]
                self.assertEqual(set(ids[:len(expected)]), expected)
                self.assertNotIn(saved_id, ids)
                self.assertIn(334, ids[:len(expected)])
                self.assertEqual(result["profile_summary"]["recent_queries"], ["三体"])

    def test_every_stocked_category_and_standard_topic_can_be_confirmed(self):
        engine = self.engine
        for category in BOOK_CATEGORIES:
            pool = {i for i, b in engine._books.items() if b["category"] == category}
            if pool:
                with self.subTest(category=category):
                    self.assertEqual(engine._confirmed_focus([min(pool)], category), (category, pool))
        for topic, ids in engine._detail_tags.by_standard.items():
            with self.subTest(topic=topic):
                self.assertEqual(engine._confirmed_focus(ids[:1], topic), (topic, set(ids)))

    def test_confirmed_interest_matches_titles_terms_and_fine_tags(self):
        engine = self.engine
        tags = engine._detail_tags
        for saved, query, expected in [
            (1, "推荐几本编程类的书", "编程"), (1, "PYTHON", "Python开发"),
            (171, "《Python基础教程》", "Python开发"), (127, "Java编程思想", "Java开发"),
            (73, "C语言程序设计", "C语言开发"), (839, "嫌疑人", "侦探推理"),
            (1660, "算法", "数据结构与算法"), (1759, "价值投资", "价值投资"),
            (1526, "白夜行", "侦探推理"), (1526, "推理小说", "推理"),
            (340, "三国演义", "历史叙事"), (1698, "红楼梦", "古典文学"),
            (893, "武侠", "武侠江湖"), (332, "科学幻想", "科幻小说"),
            (81, "本格推理", "本格推理"),
        ]:
            with self.subTest(query=query):
                if expected in BOOK_CATEGORIES:
                    pool = {i for i, b in engine._books.items() if b["category"] == expected}
                elif expected in tags.by_standard:
                    pool = set(tags.by_standard[expected])
                else:
                    pool = set(tags.by_tag[expected])
                self.assertEqual(engine._confirmed_focus([saved], query), (expected, pool))
                result = engine.recommend_for_user(99, None, [saved], [query])
                ids = [b["id"] for b in result["books"]]
                self.assertEqual(len(set(ids)), 12)
                self.assertNotIn(saved, ids)
                self.assertEqual(sum(i in pool for i in ids), min(12, len(pool) - 1))
                self.assertIn(expected, result["books"][0]["reason"])

    def test_focus_respects_latest_query_conflicts_and_exclusions(self):
        engine = self.engine
        for saved in (112, 116):
            _, matches = engine._confirmed_focus([saved], "JavaScript")
            self.assertEqual(matches, {116, *engine._detail_tags.by_tag["javascript"]})
        for i, q in [(1, "Java"), (1, "JavaScript"), (112, "Java"), (81, "变格推理"), (332, "软科幻"),
                     (332, "不喜欢科幻"), (1, "不要编程"), (1, "不要Python"),
                     (1, "Java和Python"), (332, "三国演义")]:
            with self.subTest(query=q):
                self.assertEqual(engine._confirmed_focus([i], q), ("", set()))
        self.assertEqual(engine._title_matches("嫌疑人", [1526]), set())
        self.assertEqual(engine._title_matches("Python基", [171]), set())
        self.assertEqual(engine._title_matches("白夜", [1526]), set())
        shelf, recent = [332, 1], ["Python", "科幻"]
        previous = set()
        for batch in range(3):
            result = engine.recommend_for_user(99, None, shelf, recent, exclude_ids=previous)
            ids = {b["id"] for b in result["books"]}
            self.assertEqual(len(ids), 12)
            self.assertTrue(ids.isdisjoint(previous | set(shelf)))
            python = ids.intersection(engine._detail_tags.by_standard["Python开发"])
            if batch == 0:
                self.assertIn(result["books"][0]["id"], python)
                self.assertTrue(ids.intersection(engine._detail_tags.by_standard["科幻小说"]))
            else:
                self.assertTrue(python)
                self.assertTrue(ids.intersection(engine._detail_tags.by_standard["科幻小说"]))
                self.assertTrue(all("搜索和收藏" not in b["reason"] for b in result["books"]))
            previous.update(ids)
        with patch.object(engine, "_detail_tags", None):
            books = engine.recommend_for_user(99, None, [1526], ["推理"])["books"]
            self.assertTrue(all(b["category"] == "推理" for b in books))
            self.assertEqual(engine._confirmed_focus([1], "Python"), ("", set()))

    def test_latest_title_cannot_take_over_a_mixed_shelf_on_first_load_or_reload(self):
        engine = self.engine
        shelf = [73, 333, 340, 839, 1399]
        queries = ["活着", "三国演义", "嫌疑人", "c语言", "三体"]
        seen = set()
        for page in range(3):
            result = engine.recommend_for_user(4, None, shelf, queries, exclude_ids=seen)
            rows = result["books"]
            ids = {b["id"] for b in rows}
            self.assertEqual(len(ids), 12)
            self.assertTrue(ids.isdisjoint(seen | set(shelf)))
            reasons = [b["reason"] for b in rows]
            if page == 0:
                self.assertIn("命运与悲剧", reasons[0])
            self.assertLess(sum("命运与悲剧" in r for r in reasons), 6)
            for topic in ("侦探推理", "C语言开发", "历史叙事", "科幻小说"):
                self.assertTrue(any(topic in r for r in reasons), (page, reasons))
            seen.update(ids)

    def test_refresh_balances_whole_shelf_and_keeps_discovery_slots(self):
        engine = self.engine
        shelf = [73, 333, 340, 839]
        queries = ["嫌疑人", "三体", "C语言"]
        first = engine.recommend_for_user(4, None, shelf, queries)
        seen = {b["id"] for b in first["books"]}
        for _ in range(2):
            result = engine.recommend_for_user(4, None, shelf, queries, exclude_ids=seen)
            self.assertEqual(result["profile_summary"], first["profile_summary"])
            books = result["books"]
            ids = {b["id"] for b in books}
            self.assertEqual(len(ids), 12)
            self.assertTrue(ids.isdisjoint(seen | set(shelf)))
            for topic in ("科幻小说", "C语言开发", "历史叙事", "侦探推理"):
                self.assertTrue(ids.intersection(engine._detail_tags.by_standard[topic]))
            self.assertEqual(sum(b["reason"].startswith("根据你的书架") for b in books), 8)
            seen.update(ids)
        self.assertEqual(first, engine.recommend_for_user(4, None, shelf, queries))

    def test_refresh_weights_repeat_interests_and_respects_historical_als(self):
        engine = self.engine
        shelf = [1526, 839, 1]
        for account, slots in ((None, 8), (865, 4)):
            first = engine.recommend_for_user(1, account, shelf, [])
            seen = {b["id"] for b in first["books"]}
            more = engine.recommend_for_user(1, account, shelf, [], exclude_ids=seen)
            picks = [b["reason"] for b in more["books"] if b["reason"].startswith("根据你的书架")]
            self.assertEqual(len(picks), slots)
            self.assertGreater(sum("侦探推理" in reason for reason in picks),
                               sum("Python开发" in reason for reason in picks))
            self.assertTrue(seen.isdisjoint(b["id"] for b in more["books"]))
        # Excluding training ratings for offline evaluation is not a page refresh.
        with patch.object(engine, "_mix_refresh", side_effect=AssertionError("unexpected refresh")):
            engine.recommend_for_user(1, 865, shelf, [], exclude_ids=set(shelf) | {333})

    def test_refresh_skips_same_author_editions_but_keeps_sequels(self):
        engine = self.engine
        self.assertEqual(engine._edition_keys[69], engine._edition_keys[71])
        self.assertEqual(len({engine._edition_keys[i] for i in (332, 333, 334)}), 3)
        available = {69, 71, 332, 334}
        for shown in (set(), {69}):
            excluded = (set(engine._books) - available) | shown
            more = engine.recommend_for_user(4, None, [333], ["三体"], 12, excluded)
            ids = {b["id"] for b in more["books"]}
            self.assertTrue({332, 334} <= ids)
            self.assertEqual(len(ids & {69, 71}), 0 if shown else 1)

    def test_refresh_fills_after_exhaustion_without_duplicates(self):
        engine = self.engine
        first = engine.recommend_for_user(4, None, [332], ["三体"])
        seen = {b["id"] for b in first["books"]}
        self.assertTrue(set(engine._detail_tags.by_standard["科幻小说"]) <= seen | {332})
        for size in (1, 5, 12, 30):
            more = engine.recommend_for_user(4, None, [332], ["三体"], size, seen)
            ids = {b["id"] for b in more["books"]}
            self.assertEqual(len(ids), size)
            self.assertTrue(ids.isdisjoint(seen | {332}))
            seen.update(ids)
        last = engine.recommend_for_user(4, None, [332], ["三体"], 12, set(engine._books) - {333, 1})
        self.assertEqual({b["id"] for b in last["books"]}, {333, 1})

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
            engine._query_cache.clear()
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
