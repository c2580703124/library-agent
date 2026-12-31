"""Export reproducible teaching examples with the unmodified online engine.

Run at repository root: python frontend/scripts/export-algorithm.py
Uses one embedding batch for the five synthetic searches. No user records.
"""
import json
import sys
from pathlib import Path
from collections import Counter
from unittest.mock import patch

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
load_dotenv(Path.cwd() / ".env", interpolate=False)
from data_pipeline import embedding
from data_pipeline.recommender import BookSearchEngine
from data_pipeline.detail_tags import TAG_CANDIDATE_LIMIT, TAG_SHARE
from trace_scores import trace

CASES = [
    ("科幻", [332], ["科幻"]),
    ("编程", [1], ["Python"]),
    ("推理", [1526], ["推理"]),
    ("投资", [1759], ["价值投资"]),
    ("多兴趣", [1399, 73, 333, 340, 839], ["活着", "三国演义", "嫌疑人", "C语言", "三体"]),
]


def main():
    engine = BookSearchEngine()
    index, tags, catalog = engine._candidates, engine._detail_tags, engine._books
    assert engine.vectors_loaded and index.fold_in_ready and tags
    analytics = json.loads((ROOT / "data/spark_analytics.json").read_text(encoding="utf8"))
    data = {"stats": {k: analytics[k] for k in ["pure_book_count", "total_users", "total_ratings",
                                                "train_ratings", "test_ratings", "als_metrics"]},
            "books": {}, "cases": [], "topics": len(tags.by_standard), "fine": len(tags.by_tag)}
    raw_tags = json.loads((ROOT / "data/book_detail_tags.json").read_text(encoding="utf8"))["tags"]

    def remember(i):
        if i not in data["books"]:
            b = catalog[i]
            data["books"][i] = dict(title=b["title"], category=b["category"], author=b["author"],
                                    rating=b["rating"], cover=b["cover_url"], topics=tags.standard[i],
                                    tags=raw_tags[str(i)])
        return i

    data["cold"] = [remember(b["id"]) for b in engine.recommend_for_user(0, None, [], [])["books"]]
    with httpx.Client() as client:
        vectors = embedding.embed(client, [" ".join(q) for _, _, q in CASES], timeout=20)
    for (label, shelf, queries), vector in zip(CASES, vectors, strict=True):
        with patch.object(engine, "_query", return_value=vector):
            similarity, _ = engine._interest(shelf, queries)
            seen, pages = set(), []
            for _ in range(3):
                result = engine.recommend_for_user(0, None, shelf, queries, limit=12, exclude_ids=seen)
                assert result["strategy"] == "als_vector_hybrid"
                page = [dict(id=remember(b["id"]), score=b["match_score"], reason=b["reason"])
                        for b in result["books"]]
                assert len(page) == 12 and all(r["id"] not in seen.union(shelf) for r in page)
                pages.append(page)
                seen.update(r["id"] for r in page)
        blocked = set(shelf)
        if len(shelf) > 1:
            keys = {engine._edition_keys[i] for i in shelf}
            blocked.update(i for i, k in engine._edition_keys.items() if k in keys)
        als = index.fold_in(shelf, blocked)
        coread = index.for_user(None, shelf)[1]
        details = tags.scores(shelf, queries)
        category = Counter(catalog[i]["category"] for i in shelf)
        stages = [set(als) - blocked, set(coread) - blocked]
        union = stages[0] | stages[1]
        extra = sorted(details.keys() - union - blocked,
                       key=lambda i: (-details[i][0], -catalog[i]["weighted_score"], i))[:TAG_CANDIDATE_LIMIT]
        stages.append(set(extra))
        union.update(extra)
        focus, ids = engine._confirmed_focus(shelf, queries[0])
        if len(shelf) > 1:
            for pool in engine._shelf_interests(shelf)[1].values():
                ids.update(pool)
        stages.append(ids - union - blocked)
        union.update(stages[-1])
        rows = {}
        for r in pages[0]:
            i = r["id"]
            assert i in union
            a, c = als.get(i, 0), coread.get(i, 0)
            b = catalog[i]
            parts = [.2 * a + .8 * c, float(similarity[engine._index[i]]),
                     (1-TAG_SHARE)*category[b["category"]]/len(shelf) + TAG_SHARE*details.get(i, (0,))[0],
                     b["weighted_score"]/5]
            assert abs(sum(w*p for w,p in zip([.45,.35,.12,.08],parts)) - r["score"]) < 1e-6
            rows[i] = dict(parts=[round(float(p), 7) for p in parts],
                           paths=[j for j, pool in enumerate(stages) if i in pool])
        counts = [len(stages[0]),len(stages[1]),len(stages[0]&stages[1]),len(extra),len(stages[-1]),len(union)]
        data["cases"].append(dict(label=label, shelf=[remember(i) for i in shelf], queries=queries,
                                  pages=pages, rows=rows, counts=counts, focus=focus))
        print(label, counts, [catalog[r["id"]]["title"] for r in pages[0][:3]])
    trace(data, engine, ROOT / "data/recommend/ratings.csv")
    output = ROOT / "frontend/src/data/algorithmExamples.json"
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    main()
