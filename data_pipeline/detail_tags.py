"""Optional DeepSeek tag signals, kept separate from the public book catalog."""
from collections import Counter, defaultdict
import json
from math import exp, sqrt
from pathlib import Path
import re
import unicodedata

from .standard_topics import book_topics, exact_topics, match_topics

TAG_FILE = "book_detail_tags.json"
TOPIC = re.compile(r"科幻|奇幻|武侠|推理|悬疑|言情|历史|冒险|编程|心理|投资|文学|哲学|经济|传记")
TOPIC_ALIASES = {"科学幻想": "科幻"}
TAG_SHARE = 2 / 3
TAG_CANDIDATE_LIMIT = 32

# Only reviewed equivalents. Similar vectors, a shared topic or a shared
# substring do not imply that two labels mean the same thing.
TAG_ALIASES = {
    "校园青春": "青春校园", "随笔散文": "散文随笔", "青春残酷": "残酷青春",
    "戏剧经典": "经典戏剧", "经典爱情": "爱情经典", "美食旅行": "旅行美食",
    "悲剧爱情": "爱情悲剧", "推理悬疑": "悬疑推理", "推理短篇": "短篇推理",
    "失踪案": "失踪案件", "叙述诡计": "叙述性诡计", "现代诗": "现代诗歌",
    "旅游指南": "旅行指南", "旅途见闻": "旅行见闻", "三角恋": "三角恋情",
    "明朝历史": "明代历史", "童年记忆": "童年回忆", "成长记忆": "成长回忆",
    "校园回忆": "校园记忆", "兄弟情义": "兄弟情谊", "少年友情": "少年友谊",
    "记忆丧失": "失忆", "旧北京": "老北京", "城市孤独": "都市孤独",
    "猫的视角": "猫视角", "股票市场": "股市", "经济趋势": "经济走势",
    "协同开发": "协作开发", "源码剖析": "源码分析", "性能调优": "性能优化",
    "Python语言": "Python", "C++语言": "C++", "Scheme语言": "Scheme",
}

# Don't infer a sibling subgenre solely from a common parent topic.
SUBGENRES = {"科幻": {"硬科幻", "软科幻"}, "推理": {"本格推理", "变格推理"}}
CONTRASTS = (*SUBGENRES.values(), {"监督学习", "无监督学习"}, {"理性决策", "非理性决策"},
             {"乌托邦", "反乌托邦"}, {"微观经济", "宏观经济"}, {"东方哲学", "西方哲学"},
             {"一战背景", "二战背景"}, {"现代主义", "现实主义"})


def normalize_tag(value):
    return re.sub(r"[^\w+#]+|_", "", unicodedata.normalize("NFKC", value).casefold())


ALIASES = {normalize_tag(src): dst for src, dst in TAG_ALIASES.items()}


def canonical_tag(value):
    return ALIASES.get(normalize_tag(value), value.strip())


def phrase_matches(tag, phrase):
    if tag.isascii():
        return tag == phrase
    if tag not in phrase:
        return False
    # 无监督学习、非理性决策、反乌托邦 must not imply their opposites.
    return re.search(r"(?<![无非反不])" + re.escape(tag), phrase) is not None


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
            normalized = tuple(dict.fromkeys(normalize_tag(canonical_tag(tag)) for tag in tags))
            self.by_book[book] = normalized
            for tag in normalized:
                self.by_tag[tag].append(book)
            for topic in set().union(*(topics(tag) for tag in normalized)):
                self.by_topic[topic].append(book)
        self.standard = {i: book_topics(tags) for i, tags in self.by_book.items()}
        self.by_standard = defaultdict(list)
        for book, labels in self.standard.items():
            for label in labels:
                self.by_standard[label].append(book)

    def title_topic(self, book, title):
        """Use the title to reinforce topics supported by the book's own fine tags."""
        tags = self.by_book[book]
        votes = Counter(topic for tag in tags for topic in match_topics(tag))
        in_title = match_topics(title)
        # e.g. 演义 in 三国演义 reinforces 历史演义 over the format 章回体.
        linked = {topic for tag in tags if any(tag[j:j+2] in title for j in range(len(tag)-1))
                  for topic in exact_topics(tag)}
        first = match_topics(tags[0])
        return max(votes, key=lambda t: (t in in_title, votes[t], t in linked, t in first,
                                         len(self.by_standard[t]), t), default="")

    def query_topic(self, query):
        """Resolve one unambiguous topic or fine tag, without widening specific subgenres."""
        tag = normalize_tag(canonical_tag(TOPIC_ALIASES.get(query, query)))
        if any(tag in group for group in CONTRASTS):
            return tag, self.by_tag.get(tag, ())
        matches = exact_topics(tag)
        # Short topic names such as Python include books tagged Python编程 too.
        # A more specific tag such as JavaScript must not expand to all Web books.
        if tag in self.by_tag and not (len(matches) == 1 and tag in normalize_tag(matches[0])):
            return tag, self.by_tag[tag]
        if len(matches) == 1:
            return matches[0], self.by_standard.get(matches[0], ())
        return "", ()

    @staticmethod
    def _credit(matches, books, score, evidence):
        for book in books:
            previous = matches.get(book)
            if previous is None or (score, evidence) > previous:
                matches[book] = (score, evidence)

    def _credit_topic(self, matches, topic, signals, score):
        subgenres = SUBGENRES.get(topic, set())
        requested = {s for s in subgenres if any(phrase_matches(s, t) for t in signals)}
        books = self.by_topic[topic]
        if requested:
            books = [book for book in books
                     if subgenres.isdisjoint(self.by_book[book]) or not requested.isdisjoint(self.by_book[book])]
        self._credit(matches, books, score, topic)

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
            self._credit_topic(matches, topic, tag_counts, .6 * n / len(shelf))
        return matches

    def _from_queries(self, queries):
        matches = {}
        if not queries:
            return matches
        phrases = [normalize_tag(query) for query in queries]
        for tag in self.by_tag.keys() | ALIASES.keys():
            if any(phrase_matches(tag, phrase) for phrase in phrases):
                canonical = normalize_tag(canonical_tag(tag))
                self._credit(matches, self.by_tag.get(canonical, ()), 1., canonical)
        for topic in set().union(*(topics(phrase) for phrase in phrases)):
            self._credit_topic(matches, topic, phrases, .65)
        return matches

    def legacy_scores(self, shelf, queries):
        """Frozen two-level reference for the offline comparison."""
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

    @staticmethod
    def _accumulate(counts, postings, size):
        # Each distinct feature votes once per source book. Downweight broad
        # topics and saturate gradually, without truncating to one best match.
        totals, reasons = defaultdict(float), {}
        for label, frequency in counts.items():
            books = postings.get(label, ())
            vote = frequency / sqrt(size) * sqrt(50 / (50 + len(books)))
            for book in books:
                totals[book] += vote
                if book not in reasons or (vote, label) > reasons[book]:
                    reasons[book] = (vote, label)
        return {i: (1 - exp(-total), reasons[i][1]) for i, total in totals.items()}

    def _combined(self, fine, standard, size):
        detailed = self._accumulate(fine, self.by_tag, size)
        general = self._accumulate(standard, self.by_standard, size)
        # A shared parent alone cannot override a specific, conflicting request.
        excluded = set()
        for group in CONTRASTS:
            requested = group.intersection(fine)
            if requested and requested != group:
                opposing = set().union(*(self.by_tag.get(t, ()) for t in group - requested))
                for t in requested:
                    opposing.difference_update(self.by_tag.get(t, ()))
                excluded.update(opposing)
        result = {}
        for book in detailed.keys() | general.keys():
            exact, label = detailed.get(book, (0., ""))
            broad, topic = general.get(book, (0., ""))
            if book in excluded:
                broad = 0.
            if exact or broad:
                result[book] = (.5 * exact + .5 * broad, label or topic)
        return result

    def scores(self, shelf, queries):
        """Rank by both shared standard topics and shared fine labels."""
        shelf = list(dict.fromkeys(shelf))
        from_books, from_search = {}, {}
        if shelf:
            fine = Counter(tag for i in shelf for tag in self.by_book[i])
            standard = Counter(topic for i in shelf for topic in self.standard[i])
            from_books = self._combined(fine, standard, len(shelf))
        if queries:
            phrases = sorted({normalize_tag(canonical_tag(q)) for q in queries if q.strip()})
            fine, standard = Counter(), Counter()
            for phrase in phrases:
                labels = {normalize_tag(canonical_tag(t)) for t in self.by_tag.keys() | ALIASES.keys()
                          if phrase_matches(t, phrase)}
                # Don't double count e.g. 推理 inside 本格推理.
                labels = {t for t in labels if not any(t != other and t in other for other in labels)}
                fine.update(sorted(labels))
                standard.update(sorted(set(match_topics(phrase)).union(*(match_topics(t) for t in labels))))
            from_search = self._combined(fine, standard, max(1, len(phrases)))
        if not from_books or not from_search:
            return from_books or from_search
        result = {}
        for book in from_books.keys() | from_search.keys():
            a, label = from_books.get(book, (0., ""))
            b, query = from_search.get(book, (0., ""))
            result[book] = (.75 * a + .25 * b, label if .75 * a >= .25 * b else query)
        return result
