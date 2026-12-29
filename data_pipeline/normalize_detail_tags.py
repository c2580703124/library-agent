"""Apply reviewed synonyms offline. Optionally audit BGE suggestions without applying them."""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import httpx
import numpy as np
from dotenv import load_dotenv

from . import embedding as emb
from .catalog import ROOT, database_path, load_catalog
from .detail_tags import DetailTagIndex, TAG_FILE, canonical_tag, normalize_tag

CACHE_PATH = ROOT / "data/intermediate/v2/detail_tag_vectors.npz"
RAW_BACKUP_PATH = ROOT / "data/intermediate/v2/book_detail_tags_raw.json"
REPORT_PATH = ROOT / "data/intermediate/v2/tag_normalization_report.json"
BATCH_SIZE = 64
SLEEP_SECONDS = 0.2


def collect_unique_tags(raw_tags: dict[str, list[str]]) -> tuple[list[str], Counter]:
    """Return tags ordered by frequency desc, shorter display form, then code point."""
    norm_counts: Counter = Counter()
    display_counts: dict[str, Counter] = defaultdict(Counter)
    for book_tags in raw_tags.values():
        seen_in_book = set()
        for tag in book_tags:
            key = normalize_tag(tag)
            display_counts[key][tag.strip()] += 1
            if key not in seen_in_book:
                norm_counts[key] += 1
                seen_in_book.add(key)

    canonical_display = {
        key: sorted(forms.items(), key=lambda item: (-item[1], len(item[0]), item[0]))[0][0]
        for key, forms in display_counts.items()
    }
    ordered_keys = sorted(
        norm_counts,
        key=lambda key: (-norm_counts[key], len(canonical_display[key]), canonical_display[key]),
    )
    ordered_displays = [canonical_display[key] for key in ordered_keys]
    ordered_counts = Counter({canonical_display[key]: norm_counts[key] for key in ordered_keys})
    return ordered_displays, ordered_counts


def embed_tags(tags: list[str], cache_path: Path, batch_size: int = BATCH_SIZE) -> np.ndarray:
    """Embed tags via SiliconFlow BGE with on-disk cache so threshold tuning is offline."""
    if cache_path.is_file():
        with np.load(cache_path, allow_pickle=False) as archive:
            cached_tags = archive["tags"].tolist()
            cached_vectors = archive["vectors"]
            if cached_tags == tags and cached_vectors.shape[0] == len(tags):
                return emb.normalize(cached_vectors, len(tags))

    load_dotenv(ROOT / ".env")
    if not emb.api_key():
        raise ValueError("Missing EMBEDDING_API_KEY in environment or .env")

    chunks = []
    total = len(tags)
    with httpx.Client() as client:
        for start in range(0, total, batch_size):
            batch = tags[start:start + batch_size]
            last_error = None
            for attempt in range(3):
                try:
                    chunks.append(emb.embed(client, batch, timeout=30.0))
                    last_error = None
                    break
                except Exception as exc:
                    last_error = exc
                    time.sleep(1.0 * (2 ** attempt))
            if last_error is not None:
                raise RuntimeError(f"Failed embedding batch at {start}") from last_error
            done = min(start + batch_size, total)
            if done == total or (start // batch_size) % 10 == 0:
                print(f"Embedded {done}/{total} tags", flush=True)
            if done < total:
                time.sleep(SLEEP_SECONDS)

    vectors = np.vstack(chunks).astype(np.float32)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = cache_path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp_path, tags=np.asarray(tags, dtype=str), vectors=vectors)
    tmp_path.replace(cache_path)
    return vectors


def cluster_tags(
    tags: list[str],
    vectors: np.ndarray,
    counts: Counter,
    threshold: float,
    min_center_count: int = 1,
) -> tuple[dict[str, str], dict[str, list[str]]]:
    """
    Greedy frequency-first star clustering.
    Every merged tag is directly >= threshold similar to its canonical cluster center.
    """
    similarities = vectors @ vectors.T
    assigned: dict[str, str] = {}
    clusters: dict[str, list[str]] = {}
    centers: list[int] = []

    for idx, tag in enumerate(tags):
        best_center = -1
        best_sim = threshold
        for center_idx in centers:
            sim = float(similarities[idx, center_idx])
            if sim >= best_sim:
                best_sim = sim
                best_center = center_idx
        if best_center >= 0:
            center_tag = tags[best_center]
            assigned[tag] = center_tag
            clusters[center_tag].append(tag)
        else:
            assigned[tag] = tag
            clusters[tag] = [tag]
            if counts[tag] >= min_center_count:
                centers.append(idx)

    return assigned, clusters


def rewrite_book_tags(raw_tags: dict[str, list[str]]) -> dict[str, list[str]]:
    """Map book tags to canonical names while preserving 3..5 unique normalized tags per book."""
    result: dict[str, list[str]] = {}
    displays = {normalize_tag(t): canonical_tag(t) for t in collect_unique_tags(raw_tags)[0]}
    for work_id, book_tags in raw_tags.items():
        updated: list[str] = []
        seen_norm: set[str] = set()
        for tag in book_tags:
            canonical = displays[normalize_tag(tag)]
            key = normalize_tag(canonical)
            if len(key) >= 2 and key not in seen_norm:
                updated.append(canonical)
                seen_norm.add(key)
        if len(updated) < 3:
            raise ValueError(f"Book {work_id} has fewer than three distinct tags after review")
        result[work_id] = updated
    return result


def summarize_tags(book_tags: dict[str, list[str]]) -> dict:
    counter = Counter(normalize_tag(t) for tags in book_tags.values() for t in tags)
    total = sum(counter.values())
    once = sum(1 for n in counter.values() if n == 1)
    return {
        "books": len(book_tags),
        "total_tag_mentions": total,
        "unique_tags": len(counter),
        "appear_once": once,
        "appear_once_ratio": round(once / max(1, len(counter)), 4),
        "appear_ge_5": sum(1 for n in counter.values() if n >= 5),
        "appear_ge_10": sum(1 for n in counter.values() if n >= 10),
        "top_15": counter.most_common(15),
    }


def write_tag_file(destination: Path, model: str, tags: dict[str, list[str]], books: dict) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp = destination.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({"model": model, "tags": tags}, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )
    DetailTagIndex(tmp, books)
    tmp.replace(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=database_path().with_name(TAG_FILE))
    parser.add_argument("--source-raw", type=Path, default=RAW_BACKUP_PATH)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=CACHE_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    parser.add_argument("--threshold", type=float, default=0.76)
    parser.add_argument("--min-center-count", type=int, default=1)
    parser.add_argument("--embed-only", action="store_true")
    parser.add_argument("--review", action="store_true", help="Report all BGE proposals for manual review")
    parser.add_argument("--apply", action="store_true", help="Write normalized tags to --input")
    args = parser.parse_args()

    books, _ = load_catalog()
    if not args.source_raw.is_file():
        parser.error("Missing raw labels. Export the archived DeepSeek labels with export_detail_tags --output "
                     "data/intermediate/v2/book_detail_tags_raw.json first.")
    source_path = args.source_raw.resolve()
    destinations = [args.output, args.report, args.cache, args.input if args.apply else None]
    if any(path and path.resolve() == source_path for path in destinations):
        parser.error("Keep the original labels separate from the normalized output")
    DetailTagIndex(source_path, books)
    payload = json.loads(source_path.read_text(encoding="utf8"))
    raw_tags = payload["tags"]
    model = payload["model"]

    tags, counts = collect_unique_tags(raw_tags)
    print(f"Loaded {len(raw_tags)} books, {len(tags)} unique tags from {source_path}", flush=True)
    suggestions = []
    if args.review or args.embed_only:
        vectors = embed_tags(tags, args.cache)
        if args.embed_only:
            print(f"CACHE_READY path={args.cache} shape={vectors.shape}", flush=True)
            return
        mapping, _ = cluster_tags(tags, vectors, counts, args.threshold, args.min_center_count)
        for original, suggested in mapping.items():
            if original == suggested:
                continue
            canonical = canonical_tag(original)
            suggestions.append(dict(original=original, proposed=suggested, applied=canonical,
                                    accepted=canonical == suggested, books=counts[original]))

    normalized_tags = rewrite_book_tags(raw_tags)
    before = summarize_tags(raw_tags)
    after = summarize_tags(normalized_tags)
    report = {
        "source": source_path.name,
        "policy": "reviewed_aliases_only",
        "applied_aliases": {tag: canonical_tag(tag) for tag in tags if tag != canonical_tag(tag)},
        "changed_books": sum(raw_tags[i] != row for i, row in normalized_tags.items()),
        "before": before,
        "after": after,
    }
    if args.review:
        report.update(review_threshold=args.threshold, min_center_count=args.min_center_count,
                      proposals=suggestions)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")

    print(
        f"NORMALIZE_OK reviewed_aliases={len(report['applied_aliases'])} proposals={len(suggestions)} "
        f"unique: {before['unique_tags']} -> {after['unique_tags']} | "
        f"once: {before['appear_once']} ({before['appear_once_ratio']:.1%}) -> "
        f"{after['appear_once']} ({after['appear_once_ratio']:.1%})",
        flush=True,
    )

    if args.output is not None:
        write_tag_file(args.output, model, normalized_tags, books)
        print(f"WROTE candidate={args.output}", flush=True)
    if args.apply:
        write_tag_file(args.input, model, normalized_tags, books)
        print(f"APPLIED output={args.input}", flush=True)


if __name__ == "__main__":
    main()
