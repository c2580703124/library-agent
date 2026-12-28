"""Smoke-test the v2 SQLite recommendation interface."""
import argparse

from .recommender import BookSearchEngine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/library.db")
    args = parser.parse_args()
    engine = BookSearchEngine(db_path=args.db)
    results = engine.search_books("Python", top_k=5)
    print("books", engine.book_count, "vectors", engine.vector_count, "ALS", engine.als_available)
    print("search", engine.mode_used, [book["title"] for book in results])
    recommendations = engine.recommend_for_user(1, 865, [1], ["Python"], limit=5)
    print("recommend", recommendations["strategy"], recommendations["profile_summary"])
    for book in recommendations["books"]:
        print(book["id"], book["title"], book["reason"])
    for rank_type in ("weighted", "rating", "popular"):
        print(rank_type, [book["title"] for book in engine.get_rankings(rank_type, limit=5)])


if __name__ == "__main__":
    main()
