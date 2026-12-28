"""python -m unittest data_pipeline.test_recommender -v. No API requests or writes to live DB."""
import contextlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import httpx
import numpy as np

from shared.schemas import BookCard
from . import embedding as emb
from .build_embeddings import build
from .catalog import load_catalog, FIELDS
from .recommender import BookSearchEngine


class EngineTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"DB_PATH":"snapshot","EMBEDDING_API_KEY":"",
                                      "EMBEDDING_MODEL":emb.MODEL,"EMBEDDING_BASE_URL":emb.BASE})
        env.start()
        self.addCleanup(env.stop)
        self.engine = BookSearchEngine()

    def test_books_only_snapshot(self):
        books, neighbors = load_catalog()
        self.assertTrue(set(books).isdisjoint({382, *range(1142, 1151), 1837}))
        self.assertEqual(set(books), set(neighbors))
        self.assertTrue(all(len(group) == 6 for group in neighbors.values()))
        with (Path(__file__).resolve().parents[1] / "data/intermediate/books_2025.jsonl").open(encoding="utf8") as f:
            for b in map(json.loads,f):
                self.assertEqual(b["source"]["item_type"], "book")
                self.assertTrue(3 <= len(set(b["tags"])) == len(b["tags"]) <= 5)
                self.assertTrue(50 <= len(b["summary"]) <= 80)
                self.assertIn(b["model"], ("local","deepseek-flash"))

    def test_search(self):
        e = self.engine
        self.assertEqual(e.book_count,2025)
        self.assertFalse(e.vectors_loaded)
        self.assertEqual(e.search_books("三体")[0]["id"],310)
        rows = e.search_books("像三体一样宏大的科幻",top_k=5)
        self.assertEqual(len(rows),5)
        self.assertTrue(all(x["id"]!=310 and x["category"]=="科幻奇幻" for x in rows))
        self.assertEqual(e.mode_used,"keyword")
        rows = e.search_books(tags=["推理"],author="东野圭吾",category="文学小说",min_rating=7)
        self.assertTrue(rows)
        for b in rows:
            BookCard.model_validate(b)
            self.assertIn("东野圭吾",b["author"])
            self.assertTrue(any("推理" in tag for tag in b["tags"]))
            self.assertGreaterEqual(b["rating"],7)
            self.assertEqual(b["category"],"文学小说")
        self.assertEqual(e.search_books("not_a_real_book_xyzxyz"),[])
        self.assertEqual(e.search_books(top_k=0),[])
        self.assertEqual(e.search_books("Python",category="经济理财",author="东野圭吾"),[])

    def test_shelf_and_rankings(self):
        e = self.engine
        for name,field in (("weighted","weighted_score"),("popular","rating_count"),("rating","rating")):
            rows = e.get_rankings(name,"计算机",10)
            eligible = [b for b in e._books.values() if b["category"]=="计算机"
                        and (name!="rating" or b["rating_count"]>=50)]
            self.assertEqual(len(rows),min(10,len(eligible)))
            self.assertTrue(rows)
            self.assertTrue(all(x["category"]=="计算机" for x in rows))
            scores = [b[field] for b in rows]
            self.assertEqual(scores,sorted(scores,reverse=True))
            if name=="rating":
                self.assertTrue(all(b["rating_count"]>=50 for b in rows))
        self.assertRaises(ValueError,e.get_rankings,"invalid")
        self.assertEqual(e.recommend_for_user(9,[],[])["strategy"],"cold_start_popular")
        first = e.recommend_for_user(1,[310,310,99999],[],limit=5)
        self.assertEqual(first["profile_summary"]["shelf_count"],1)
        self.assertEqual(first["strategy"],"tag_keyword")
        self.assertEqual(first["books"][0]["id"],311)
        blocked = {b["id"] for b in first["books"]}
        result = e.recommend_for_user(1,[310],["科幻"],limit=5,exclude_ids=blocked)
        self.assertEqual(len(result["books"]),5)
        for b in result["books"]:
            BookCard.model_validate(b)
            self.assertTrue(b["reason"])
            self.assertNotIn(b["id"],blocked|{310})
        self.assertEqual(e.recommend_for_user(1,[],["机器学习"])["books"][0]["title"],"机器学习")
        first["books"][0]["tags"].clear()
        self.assertTrue(e.search_books("三体Ⅱ")[0]["tags"])

    def test_sqlite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"example.db"
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE books ("+",".join(FIELDS)+")")
            book = self.engine.get_rankings(limit=1)[0]
            db.execute("INSERT INTO books VALUES ("+",".join("?" for k in FIELDS)+")",
                       [json.dumps(book[k]) if k=="tags" else book[k] for k in FIELDS])
            db.commit()
            db.close()
            self.assertEqual(BookSearchEngine(db_path=str(path)).get_rankings(),[book])

    def test_index_and_fallback(self):
        os.environ["EMBEDDING_API_KEY"]="mock-only"
        calls = []
        def response(request):
            body = json.loads(request.content)
            self.assertEqual(body["model"],emb.MODEL)
            calls.append(len(body["input"]))
            data = []
            for i,text in enumerate(body["input"]):
                v = [0.]*1024
                v[0 if "三体" in text else 1] = 3.
                data.append({"embedding":v,"index":i})
            return httpx.Response(200,json={"data":data[::-1]})
        client = httpx.Client
        def local_client(**kwargs):
            return client(transport=httpx.MockTransport(response),**kwargs)
        books,_ = load_catalog()
        with tempfile.TemporaryDirectory() as tmp, patch.object(httpx,"Client",local_client), \
                patch("data_pipeline.build_embeddings.time.sleep"), contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            v,m = root/"test.npy",root/"map.json"
            for _ in range(2):
                build(books,v,m,root/"cache")
                self.assertEqual(sum(calls),2025)
            def engine():
                return BookSearchEngine(vectors_path=str(v),book_id_map_path=str(m))
            e = engine()
            self.assertTrue(e.vectors_loaded)
            self.assertEqual(e.vector_count,2025)
            self.assertTrue(np.allclose(np.linalg.norm(e._vectors,axis=1),1))
            self.assertEqual(e.search_books("三体")[0]["id"],310)
            self.assertEqual(e.mode_used,"hybrid")
            self.assertEqual(e.recommend_for_user(2,[310],["三体"])["strategy"],"hybrid_vector_tag")
            with patch.object(emb,"query_vector",side_effect=httpx.ReadTimeout("test")):
                self.assertTrue(e.search_books("三体"))
                self.assertEqual(e.mode_used,"keyword")
                self.assertEqual(e.recommend_for_user(2,[310],["三体"])["strategy"],"tag_keyword")
            # Non-contiguous, shuffled ID maps must work without relying on row=id-1.
            v.with_suffix(".meta.json").unlink()
            np.save(v,np.load(v)[::-1])
            m.write_text(json.dumps(sorted(books,reverse=True)))
            self.assertEqual(engine().search_books("三体")[0]["id"],310)
            m.write_text("[1,1]")
            self.assertFalse(engine().vectors_loaded)
            self.assertRaises(ValueError,emb.normalize,[[0]*1024],1)
            self.assertRaises(ValueError,emb.normalize,[[1]*128],1)


if __name__ == "__main__":
    unittest.main()
