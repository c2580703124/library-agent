"""Optional DeepSeek tag signals, kept separate from the public book catalog."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import unicodedata

TAG_FILE = "book_detail_tags.json"
TOPIC = re.compile(r"科幻|奇幻|武侠|推理|悬疑|言情|历史|冒险|编程|心理|投资|文学|哲学|经济|传记")
TOPIC_ALIASES = {"科学幻想": "科幻"}
TAG_SHARE = 2 / 3
TAG_CANDIDATE_LIMIT = 32


def normalize_tag(value):
    return re.sub(r"[^\w+#]+|_", "", unicodedata.normalize("NFKC", value).casefold())


def topics(value):
    return set(TOPIC.findall(value)) | {name for alias, name in TOPIC_ALIASES.items() if alias in value}


class DetailTagIndex:
    def __init__(self, path: Path, book_ids):
        data = json.loads(path.read_text(encoding="utf8"))
        if data["model"] != "deepseek-flash" or not isinstance(data["tags"], dict):
            raise ValueError("Invalid detail tag artifact")
        raw = data["tags"]
        if set(raw) != {str(book_id) for book_id in book_ids}:
            raise ValueError("Detail tags do not match the SQLite work IDs")
        self.by_book = {}
        self.by_tag = defaultdict(list)
        self.by_topic = defaultdict(list)
        for key, tags in raw.items():
            book = int(key)
            if (not isinstance(tags, list) or not 3 <= len(tags) <= 5
                    or not all(isinstance(tag, str) and len(normalize_tag(tag)) >= 2 for tag in tags)):
                raise ValueError(f"Invalid detail tags for book {book}")
            normalized = tuple(dict.fromkeys(normalize_tag(tag) for tag in tags))
            self.by_book[book] = normalized
            for tag in normalized:
                self.by_tag[tag].append(book)
            for topic in set().union(*(topics(tag) for tag in normalized)):
                self.by_topic[topic].append(book)

    @staticmethod
    def _credit(matches, books, score, evidence):
        for book in books:
            previous = matches.get(book)
            if previous is None or (score, evidence) > previous:
                matches[book] = (score, evidence)

    def _from_shelf(self, shelf):
        matches = {}
        if not shelf:
            return matches
        tag_counts = Counter(tag for book in shelf for tag in self.by_book[book])
        topic_counts = Counter(topic for book in shelf
                               for topic in set().union(*(topics(tag) for tag in self.by_book[book])))
        for tag, n in tag_counts.items():
            self._credit(matches, self.by_tag[tag], n / len(shelf), tag)
        for topic, n in topic_counts.items():
            self._credit(matches, self.by_topic[topic], .6 * n / len(shelf), topic)
        return matches

    def _from_queries(self, queries):
        matches = {}
        if not queries:
            return matches
        phrases = [normalize_tag(query) for query in queries]
        for tag, books in self.by_tag.items():
            if any((tag == phrase if tag.isascii() else tag in phrase) for phrase in phrases):
                self._credit(matches, books, 1., tag)
        for topic in set().union(*(topics(phrase) for phrase in phrases)):
            self._credit(matches, self.by_topic[topic], .65, topic)
        return matches

    def scores(self, shelf, queries):
        shelf_matches = self._from_shelf(shelf)
        search_matches = self._from_queries(queries)
        if not search_matches:
            return shelf_matches
        if not shelf_matches:
            return search_matches
        result = {}
        for book in shelf_matches.keys() | search_matches.keys():
            from_shelf, shelf_tag = shelf_matches.get(book, (0., ""))
            from_search, search_tag = search_matches.get(book, (0., ""))
            evidence = shelf_tag if .75 * from_shelf >= .25 * from_search else search_tag
            result[book] = (.75 * from_shelf + .25 * from_search, evidence)
        return result
