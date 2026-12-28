"""Run from project root with python -m data_pipeline.demo_recommender."""
import argparse
import getpass
import os
from data_pipeline.recommender import BookSearchEngine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mysql", action="store_true", help="从 MySQL 加载，缺少密码时安全输入")
    if parser.parse_args().mysql:
        os.environ["DB_PATH"] = "mysql"
        os.environ.setdefault("MYSQL_USER","root")
        if not os.getenv("MYSQL_PASSWORD"):
            os.environ["MYSQL_PASSWORD"] = getpass.getpass("Local MySQL password: ")
    engine = BookSearchEngine()
    print("馆藏",engine.book_count,"可用向量",engine.vector_count)
    # B: pass this same engine to run_agent(search_engine=engine, ...).
    result = engine.search_books("像三体一样宏大的科幻",top_k=5)
    print("搜索",engine.mode_used,[b["title"] for b in result])
    # C: supply current account shelf/history; IDs are books.id.
    hits = engine.search_books("三体",mode="keyword")
    shelf = [x["id"] for x in hits if x["title"]=="三体"]
    rec = engine.recommend_for_user(1,shelf,["科幻"],limit=5)
    print("推荐",rec["strategy"],rec["profile_summary"])
    for b in rec["books"]:
        print(b["id"], b["title"], b["reason"])
    skip = {b["id"] for b in rec["books"]}
    more = engine.recommend_for_user(1,shelf,["科幻"],limit=5,exclude_ids=skip)
    print("换一批",[b["title"] for b in more["books"]])
    for kind in ("weighted","rating","popular"):
        print(kind,[b["title"] for b in engine.get_rankings(kind,limit=5)])


if __name__=="__main__":
    main()
