"""Compare the v2 recommendation engine with ALS and popularity on held-out ratings."""
import argparse
import csv
import json
import os
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3
from unittest.mock import patch

from . import embedding
from .catalog import ROOT, database_path
from .recommender import BookSearchEngine

CUTOFFS = (20, 30)
SHELF_SIZE = 8


def read_split(path, catalog_ids):
    seen, positives, shelves = defaultdict(set), defaultdict(set), defaultdict(list)
    popularity = Counter()
    sizes = Counter()
    pairs = set()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            user = int(row["user_id"])
            book = int(row["work_id"])
            star = int(row["star"])
            split = row["split"]
            if book not in catalog_ids or (user, book) in pairs:
                raise ValueError(f"Out-of-catalog rating or duplicate split pair: {user}/{book}")
            if split not in {"train", "test"} or not 1 <= star <= 5:
                raise ValueError(f"Invalid rating or split: {user}/{book}")
            pairs.add((user, book))
            sizes[split] += 1
            if split == "train":
                seen[user].add(book)
                popularity[book] += 1
                if star >= 4:
                    shelves[user].append((row["date"], book))
            elif star >= 4:
                positives[user].add(book)
    for events in shelves.values():
        events.sort(key=lambda event: (-int(event[0].replace("-", "")), event[1]))
    return seen, positives, shelves, popularity, sizes


def read_als(db_path, limit):
    ranked = defaultdict(list)
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for user, book, rank in db.execute(
            "SELECT dataset_user_id,book_id,rank_pos FROM als_recommendations "
            "WHERE rank_pos <= ? ORDER BY dataset_user_id,rank_pos", (limit,)
        ):
            if rank != len(ranked[user]) + 1:
                raise ValueError(f"Invalid ALS rank sequence for user {user}")
            ranked[user].append(book)
    return ranked


def summarize(rankings, positives, cutoff):
    hits = [len(positives[user].intersection(rankings[user][:cutoff])) for user in positives]
    count = len(hits)
    return dict(
        hits=sum(hits),
        users_hit=sum(n > 0 for n in hits),
        hit_rate=sum(n > 0 for n in hits) / count,
        recall=sum(n / len(relevant) for n, relevant in zip(hits, positives.values(), strict=True)) / count,
        precision=sum(hits) / (count * cutoff),
    )


def evaluate(ratings, db_path, compare_recall=False, compare_tags=False, compare_fold_in=False):
    # The semantic leg uses only the real cached book vectors. The dataset has no search logs.
    # Supply a local marker to load the index without a credential and fail on any API attempt.
    with patch.object(embedding, "api_key", return_value="evaluation-offline"), \
            patch.object(embedding, "query_vector", side_effect=AssertionError("Unexpected API call")):
        engine = BookSearchEngine(db_path=str(db_path.resolve()))
        if not engine.vectors_loaded or not engine.als_available:
            raise ValueError("Evaluation requires the aligned BGE index and the ALS recommendation table")
        candidates = engine._candidates
        detail_tags = engine._detail_tags
        if (compare_recall or compare_tags or compare_fold_in) and candidates is None:
            raise ValueError("Run build_recall.py before evaluating candidate recall")
        if compare_fold_in and not candidates.fold_in_ready:
            raise ValueError("Rebuild the candidate artifact with implicit ALS item factors")
        if compare_tags and detail_tags is None:
            raise ValueError("Run export_detail_tags before evaluating detail tags")
        if not (compare_recall or compare_tags or compare_fold_in):
            engine._candidates = None
        if not (compare_tags or compare_fold_in):
            engine._detail_tags = None
        catalog_ids = {book["id"] for book in engine.get_rankings(limit=engine.book_count)}
        seen, positives, shelves, popularity, sizes = read_split(ratings, catalog_ids)
        if not positives:
            raise ValueError("No held-out ratings of four or five stars")
        limit = max(CUTOFFS)
        als = read_als(db_path, limit)
        hot = sorted(popularity, key=lambda book: (-popularity[book], book))
        fusion, previous, implicit_only, coread_only, popular = {}, {}, {}, {}, {}
        strategies = Counter()
        for index, user in enumerate(sorted(positives), 1):
            past = seen.get(user, set())
            shelf = [book for _, book in shelves[user][:SHELF_SIZE]]
            arguments = dict(user_id=user, dataset_user_id=None if compare_fold_in else user,
                             shelf_book_ids=shelf, recent_queries=[],
                             limit=limit, exclude_ids=past)
            if compare_fold_in:
                with patch.object(candidates, "fold_in", return_value={}):
                    baseline = engine.recommend_for_user(**arguments)
                previous[user] = [book["id"] for book in baseline["books"]]
            if compare_recall or compare_tags:
                if compare_recall:
                    engine._candidates = None
                if compare_tags:
                    engine._detail_tags = None
                previous[user] = [book["id"] for book in engine.recommend_for_user(**arguments)["books"]]
                engine._candidates = candidates
                if compare_tags:
                    engine._detail_tags = detail_tags
            if compare_recall:
                implicit, coread = candidates.for_user(user, shelf)
                implicit_only[user] = list(implicit)[:limit]
                coread_only[user] = list(coread)[:limit]
            result = engine.recommend_for_user(**arguments)
            if compare_fold_in and (baseline["profile_summary"]["has_als_profile"]
                                    or result["profile_summary"]["has_als_profile"]):
                raise ValueError(f"New-user comparison used an offline profile for {user}")
            strategies[result["strategy"]] += 1
            fusion[user] = [book["id"] for book in result["books"]]
            popular[user] = [book for book in hot if book not in past][:limit]
            for ranks in (fusion[user], popular[user], als[user]):
                if len(set(ranks)) != limit or not set(ranks).issubset(catalog_ids - past):
                    raise ValueError(f"Invalid or previously rated recommendation for user {user}")
            if (compare_tags or compare_fold_in) and (len(set(previous[user])) != limit
                                                     or not set(previous[user]).issubset(catalog_ids - past)):
                raise ValueError(f"Invalid comparison list for user {user}")
            if compare_recall and any(
                len(set(row)) != len(row) or not set(row).issubset(catalog_ids - past)
                for row in (previous[user], implicit_only[user], coread_only[user])
            ):
                raise ValueError(f"Invalid candidate-only result for user {user}")
            if index % 500 == 0:
                print(f"Evaluated {index}/{len(positives)} users", flush=True)
    top_k_overlap = {
        str(cutoff): sum(set(fusion[user][:cutoff]) == set(als[user][:cutoff]) for user in positives)
        for cutoff in CUTOFFS
    }
    methods = dict(fusion=fusion, als=als, popular=popular)
    if compare_recall:
        methods.update(fusion_v2=previous, implicit_als=implicit_only, coread=coread_only)
    if compare_tags:
        methods.update(fusion_without_tags=previous)
    if compare_fold_in:
        methods.update(fusion_without_fold_in=previous)
    return dict(
        train_rows=sizes["train"], test_rows=sizes["test"],
        evaluation_users=len(positives), relevant_test_pairs=sum(map(len, positives.values())),
        relevant_cold_book_pairs=sum(book not in popularity for books in positives.values() for book in books),
        synthesized_shelf=f"latest {SHELF_SIZE} training ratings of at least four stars",
        search_history="unavailable; queries left empty",
        dataset_user_mapping="disabled for every account" if compare_fold_in else "historical accounts",
        exclude="all books rated by that user in training",
        strategies=dict(strategies),
        same_book_set_as_als_users=top_k_overlap,
        results={
            str(cutoff): {name: summarize(rankings, positives, cutoff) for name, rankings in methods.items()}
            for cutoff in CUTOFFS
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ratings", type=Path,
                        default=ROOT / os.getenv("RECOMMEND_DATA_DIR", "data/recommend") / "ratings.csv")
    parser.add_argument("--db", type=Path, default=database_path())
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compare-recall", action="store_true")
    mode.add_argument("--compare-tags", action="store_true")
    mode.add_argument("--compare-fold-in", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.ratings, args.db, args.compare_recall, args.compare_tags, args.compare_fold_in)
    filename = ("fold_in_evaluation.json" if args.compare_fold_in else
                "fusion_tags_evaluation.json" if args.compare_tags else
                "fusion_recall_evaluation.json" if args.compare_recall else "fusion_evaluation.json")
    output = args.output or ROOT / "data/intermediate/v2" / filename
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".tmp")
    temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    temporary.replace(output)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
