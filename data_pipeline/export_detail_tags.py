"""Export archived DeepSeek tags by v2 work ID without changing book data."""
import argparse
import json
from pathlib import Path

from .catalog import ROOT, database_path, load_catalog
from .detail_tags import DetailTagIndex, TAG_FILE


def export(source, destination):
    books, _ = load_catalog()
    result = {}
    with source.open(encoding="utf8") as handle:
        for line in handle:
            row = json.loads(line)
            work_id = row["raw_id"]
            if (row["model"] != "deepseek-flash" or work_id in result
                    or row["title"] != books[work_id]["title"]):
                raise ValueError(f"Archived tag record does not match the v2 book: {work_id}")
            result[work_id] = row["tags"]
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(dict(model="deepseek-flash", tags=result),
                                    ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
    DetailTagIndex(temporary, books)
    temporary.replace(destination)
    print(f"DETAIL_TAGS_OK books={len(result)} path={destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=(
        ROOT / "data/intermediate/archive_pre_v2/data/intermediate/books_2025.jsonl"
    ))
    parser.add_argument("--output", type=Path, default=database_path().with_name(TAG_FILE))
    args = parser.parse_args()
    export(args.source, args.output)


if __name__ == "__main__":
    main()
