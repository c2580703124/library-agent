"""Paired v2 test-set evaluation of the label change. Never contacts an API."""
import json
import os
from unittest.mock import patch

from . import embedding
from .catalog import ROOT
from .evaluate_fusion import CUTOFFS, SHELF_SIZE, read_split, summarize
from .recommender import BookSearchEngine


def compare(engine, seen, positives, shelves, new_account):
    index = engine._detail_tags
    rankings = {name: {} for name in ("category_only", "previous", "three_levels")}
    for n, user in enumerate(sorted(positives), 1):
        args = dict(user_id=user, dataset_user_id=None if new_account else user,
                    shelf_book_ids=[i for _, i in shelves[user][:SHELF_SIZE]],
                    recent_queries=[], exclude_ids=seen[user], limit=max(CUTOFFS))
        with patch.object(engine, "_detail_tags", None):
            baseline = engine.recommend_for_user(**args)
        with patch.object(index, "scores", index.legacy_scores):
            previous = engine.recommend_for_user(**args)
        current = engine.recommend_for_user(**args)
        for name, result in zip(rankings, (baseline, previous, current), strict=True):
            if new_account and result["profile_summary"]["has_als_profile"]:
                raise ValueError("Simulated new account used an offline profile")
            ids = [b["id"] for b in result["books"]]
            if len(ids) != max(CUTOFFS) or len(set(ids)) != len(ids) or seen[user].intersection(ids):
                raise ValueError(f"Invalid {name} list for {user}")
            rankings[name][user] = ids
        if n % 500 == 0:
            print(f"new_account={new_account} {n}/{len(positives)}", flush=True)
    result = {}
    for k in CUTOFFS:
        metrics = {name: summarize(rows, positives, k) for name, rows in rankings.items()}
        hit_sets = [{u for u, ids in rankings[name].items() if positives[u].intersection(ids[:k])}
                    for name in ("previous", "three_levels")]
        result[str(k)] = dict(metrics, gained_users=len(hit_sets[1] - hit_sets[0]),
                              lost_users=len(hit_sets[0] - hit_sets[1]))
    return result


def evaluate():
    with patch.object(embedding, "api_key", return_value="offline"), patch.object(
            embedding, "query_vector", side_effect=AssertionError("Unexpected API call")):
        engine = BookSearchEngine()
        index = engine._detail_tags
        if not (engine.vectors_loaded and engine._candidates and engine._candidates.fold_in_ready and index):
            raise ValueError("Missing aligned tags, BGE vectors, or ALS factors")
        path = ROOT / os.getenv("RECOMMEND_DATA_DIR", "data/recommend") / "ratings.csv"
        seen, positives, shelves, _, sizes = read_split(path, set(engine._books))
        coverage = {"previous": 0, "three_levels": 0}
        for user, targets in positives.items():
            shelf = [i for _, i in shelves[user][:SHELF_SIZE]]
            coverage["previous"] += len(targets.intersection(index.legacy_scores(shelf, [])))
            coverage["three_levels"] += len(targets.intersection(index.scores(shelf, [])))
        result = dict(split=sizes, users=len(positives), relevant_pairs=sum(map(len, positives.values())),
                      matched_pairs=coverage, books=len(index.standard), topics=len(index.by_standard),
                      protocol="Latest 8 training ratings >=4 as shelf. No queries. All train items excluded. "
                               "Test relevance >=4. New accounts hide user mappings and keep trained items.",
                      history=compare(engine, seen, positives, shelves, False),
                      new=compare(engine, seen, positives, shelves, True))
        return result


if __name__ == "__main__":
    report = evaluate()
    output = ROOT / "data/intermediate/v2/three_level_evaluation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    tmp.replace(output)
    print(output, report["matched_pairs"], report["history"]["20"], report["new"]["20"])
