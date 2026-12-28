# B、C 联调说明

当前快照含 2,025 部图书。更新时请同时替换代码、书目和相似书文件并重启服务。原有图书 ID 保持不变，允许跳号。旧库生成的向量不能直接复用。

在仓库根目录执行。独立联调包也可以解压到单独目录运行。包含书目 SQL、统计文件、真实 BGE 向量、检索模块、共享类型副本及书目快照。未打包历史用户、个人评分和密钥。Python 3.10 及以上即可。使用已有项目环境可以直接执行第 2 行。

```powershell
python -m pip install PyMySQL numpy httpx python-dotenv "pydantic>=2"
python -m data_pipeline.demo_recommender
python -m unittest data_pipeline.test_recommender -v
```

## MySQL 8 联调

已有最新 library_agent 的机器直接执行 python -m data_pipeline.demo_recommender --mysql，按提示输入本机密码。其他机器可在空的 library_agent 数据库内通过 MySQL 客户端执行 source data/intermediate/library_catalog.sql。该文件含 books、book_metadata、book_similarities 三张表，不含历史用户和评分。请勿覆盖已有业务表。图片可使用 cover_url，包内不含本地封面目录。

正式调用时设置 DB_PATH=mysql 和本机 MYSQL_USER、MYSQL_PASSWORD，或由调用方显式传入 db_path="mysql"。需要向量检索时在本机设置 EMBEDDING_API_KEY。缺少该密钥会自动使用关键词和标签。书目与向量一同更新后重启引擎。

- 若只做离线接口测试，DB_PATH=snapshot 可读取随包书目。
- 使用现有 MySQL 时，安装 `python -m pip install PyMySQL`，在本机 .env 设置 `DB_PATH=mysql`、`MYSQL_USER`、`MYSQL_PASSWORD`。默认连接本机 3306 端口的 library_agent，可通过 MYSQL_HOST、MYSQL_PORT、MYSQL_DATABASE 修改。只读取 books 和已有的 book_similarities。建议配置只读账号。请勿将 .env 发给其他成员。
- 引擎初始化时一次性加载书目，之后在内存筛选。书目、密钥或向量更新后重新创建实例。无须 Spark、Java 或外部模型即可跑本地版。

## B 的调用方式

```python
from data_pipeline.recommender import BookSearchEngine

engine = BookSearchEngine()
cards = engine.search_books(query="像三体一样宏大的科幻", top_k=5)
filtered = engine.search_books(category="文学小说", tags=["推理"],
                               author="东野圭吾", min_rating=7, top_k=5)
```

由 C 创建一次引擎，B 的 run_agent 直接接收 search_engine。工具参数传给 search_books，返回 BookCard 字典列表，直接使用 id 和 match_score。类别精确匹配，作者子串匹配，多个标签满足任意一个，评分为十分制。查不到就返回空列表。get_book_detail、add_to_shelf 等仍使用 C 的 db_callbacks。没有有效密钥时不会发送联网请求。

## C 的调用方式

```python
def search_response(engine, q, limit=20, mode="hybrid", **filters):
    cards = engine.search_books(query=q, top_k=limit, mode=mode, **filters)
    return dict(query=q, mode_used=engine.mode_used, total=len(cards), books=cards)

def home_response(engine, user_id, shelf_ids, recent_queries, exclude_ids=None):
    result = engine.recommend_for_user(user_id, shelf_ids, recent_queries,
                                       limit=12, exclude_ids=set(exclude_ids or ()))
    return dict(user_id=user_id, **result)

ranking = engine.get_rankings(rank_type="weighted", category="计算机", limit=20)
```

- 在同一同步请求上下文读取 mode_used。若使用线程池，把搜索和读取 mode_used 放在同一个同步函数里。示例 total 为本次返回数。实例还提供 book_count、vectors_loaded、vector_count。由 C 负责 FastAPI 路由、前端 in_shelf 标记与持久化。
- 三种榜单分别是 weighted 加权综合、rating 原始评分、popular 评价人数。rating 只展示至少 50 人评分的书，类目内可能少于 limit。其它榜单不受此门槛限制。
- 书架与排除列表使用 books.id。历史读者与网站账号编号无对应关系，不能按网站 user_id 直接读取离线 ALS 列表。在线方法只使用调用方传入的书架和搜索词。搜索词按新到旧传，最多取 5 条，未授权时由调用方不传个人数据。换一批时累计传入之前展示的 ID。空书架且无查询时按加权分冷启动。
- 无向量时按标签、主类目、近期查询和 TF-IDF 相似书综合排序。有向量时按约定混合语义、偏好和加权评分。无密钥或向量缺失、超时、维度或 ID 映射异常都可退回本地检索。match_score 用于排序，不是概率。
- 契约中的入口都是 Python 同步调用。当前没有启动网站，也不需要另开 HTTP 服务。相关书目使用 NeoDB API，展示时保留可打开的原条目来源链接，来源保存在同一快照的 source.source_url 或 MySQL book_metadata.source_url。

## A 的向量建库

```powershell
python -m data_pipeline.build_embeddings --check
python -m data_pipeline.build_embeddings
```

第一条仅核对输入。第二条需要本机 .env 的 EMBEDDING_API_KEY，按团队约定使用硅基流动 BAAI/bge-large-zh-v1.5 和 1024 维向量，默认每批 32 本。API 收到书名、作者、类目、标签和简介拼成的文本，截到 440 字符。在线混合检索会将查询文本发送至同一服务。纯关键词查询可使用 mode="keyword"。

有效批次缓存在 data/intermediate/embedding_cache，中断后重跑即可。建库成功后把 data/book_vectors.npy、data/book_id_map.json 和校验文件 data/book_vectors.meta.json 一起交付。向量顺序以 ID 映射为准。现有测试仅模拟 API，产生的数据会自动清理。
