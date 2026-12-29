"""Export a readable snapshot of the exact three levels used by the engine."""
import csv
import json
from collections import Counter

from .catalog import database_path, load_catalog
from .detail_tags import DetailTagIndex, TAG_FILE


def main():
    books, _ = load_catalog()
    directory = database_path().parent
    source = directory / TAG_FILE
    index = DetailTagIndex(source, books)
    original = json.loads(source.read_text(encoding="utf8"))["tags"]
    output = directory / "book_topics.csv"
    temporary = output.with_suffix(".tmp")
    counts = Counter()
    with temporary.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["work_id", "书名", "一级主类目", "二级标准主题", "三级细标签"])
        for i, book in books.items():
            labels = index.standard[i]
            if not labels:
                raise ValueError(f"No standard topic for work {i}. Review the rules before publishing.")
            counts.update(labels)
            title = book["title"]
            if title.lstrip().startswith(("=", "+", "-", "@")):
                title = "'" + title
            writer.writerow([i, title, book["category"], "、".join(labels), "、".join(original[str(i)])])
    temporary.replace(output)
    print(f"{output}: {len(books)} books, {len(counts)} standard topics, "
          f"{sum(counts.values())} assignments, {len(index.by_tag)} distinct fine labels")


if __name__ == "__main__":
    main()
