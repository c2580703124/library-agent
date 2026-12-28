# v2.0 SQLite 联调

将联调包解压到独立目录。推荐引擎从 SQLite 同目录加载 data/recommend_candidates.npz。部署时请使用与候选文件配套的图书 work_id 和向量索引，更新后重启服务。若已有业务库，请保留其中的用户数据，联调可直接使用独立目录中的演示库。

同目录的 data/book_detail_tags.json 按 work_id 保存 DeepSeek 细标签，供首页重排使用。主类目、原简介和返回字段沿用 SQLite 契约。旧式候选和向量仍可单独使用，缺少细标签时按原有的类目偏好打分。

在解压目录执行

~~~powershell
python -m pip install numpy httpx python-dotenv "pydantic>=2"
python -m data_pipeline.demo_recommender
python -m unittest data_pipeline.test_recommender -v
~~~

启动后端时用项目的 DB_PATH、COVERS_DIR、VECTORS_PATH、BOOK_ID_MAP_PATH 和 SPARK_ANALYTICS_PATH 指向配套文件。默认数据库是 data/library.db。C 的后端将 data/recommend/covers 挂载到 /covers，书封路径由 cover_path 映射。可在本机环境配置 EMBEDDING_API_KEY 启用 BGE 查询。缺少密钥或查询服务超时时，使用关键词检索和本地 ALS 推荐。

B、C 可复用同一个引擎实例。C 的搜索响应需在执行 search_books 的同一调用上下文中读取 engine.mode_used，向量超时后的实际模式为 keyword。健康检查可直接读取 engine.book_count、engine.vectors_loaded、engine.vector_count 和 engine.als_available。

~~~python
from data_pipeline.recommender import BookSearchEngine

engine = BookSearchEngine()
hits = engine.search_books("Python 入门", category="编程", top_k=5)
recommendations = engine.recommend_for_user(
    user_id=1, dataset_user_id=865, shelf_book_ids=[1], recent_queries=["Python"],
    limit=5,
)
rankings = engine.get_rankings("weighted", limit=10)
~~~

应用账号 ID 和数据集用户 ID 由 users 表映射。推荐接口应传入后端查出的 dataset_user_id。新账号传 None。book_id 等于 work_id 并允许跳号。id_map 存储每行向量对应的真实主键。privacy 开关生效时，按团队契约由调用方决定是否注入书架和搜索历史。

## A 重建命令

从仓库根目录执行，Spark 使用 data/recommend 的 works.csv、ratings.csv、users.csv、reviews.csv。生成数据库需要对应的 covers 目录。已有业务库时为 build_sqlite 指定独立的 --output 路径。此时向量化也应设置 DB_PATH 指向新库。

~~~powershell
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/spark_als_pipeline.py
python -m data_pipeline.build_sqlite
python -m data_pipeline.build_embeddings
python -m data_pipeline.build_embeddings --check
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/build_recall.py
python -m data_pipeline.evaluate_fusion --compare-recall
python -m data_pipeline.export_detail_tags
python -m data_pipeline.evaluate_fusion --compare-tags
python -m data_pipeline.evaluate_fusion --compare-fold-in
~~~

首页先合并隐式 ALS 与共同阅读的候选。历史用户使用各自的训练记录生成候选，新账号可根据已有书架取得共同阅读候选。两路信号均可用时，协同分为 20% 隐式 ALS 和 80% 共同阅读。随后沿用 v2.0 的融合权重，结合书架向量、类目偏好和加权星级重排。候选文件缺失时，服务使用 SQLite 中的显式 ALS 推荐。显式模型的 RMSE 和 MAE 保存在原统计文件中，候选排序的留出集评估单独写入 data/intermediate/v2/fusion_recall_evaluation.json。

命中有效主题时，细标签分占原类目偏好权重的三分之二。重排综合书架标签和搜索词匹配。没有 ALS 历史的书架用户领到的共同阅读候选较少，可补充最多 32 本匹配主题的书。export_detail_tags 使用本地归档中的旧 DeepSeek 书目，通过原始作品号 raw_id 对齐 work_id，仅导出细标签。细标签的对照评估独立写入 data/intermediate/v2/fusion_tags_evaluation.json。

新版候选文件还保存了与 work_id 对齐的隐式 ALS 图书因子。缺少历史用户映射时，首页把收藏当作正反馈，固定图书因子，使用 NumPy 拟合一个临时用户向量并生成最多 96 本个人候选。后端依旧传 shelf_book_ids，SQLite 表与响应字段沿用 v2.0。策略字段反映当前有无 ALS 分数，has_als_profile 字段继续表示是否有离线历史画像。旧版文件没有图书因子时，书架继续走共同阅读和向量路线。新用户对照评估将同一测试集中的用户统一视为无历史账号，仅根据训练期书架推断兴趣，结果写入 data/intermediate/v2/fold_in_evaluation.json。

当前批次的 ratings.csv 有 115,803 条训练评分和 6,670 条测试评分，短评 6,628 条。Spark 统计来自这批已过滤的 CSV，total_works 为 2,025，excluded_non_book_count 为 0。类目分布按契约保留「影视音乐」的零计数。0 星表示无训练评分，评分直方图统计有训练评分的 1,925 本图书。没有 ALS 因子的图书按同类和贝叶斯分顺序补足相似书，similarity 为 0，表示没有 ALS 相似度证据。其他相似书以 ALS 物品因子的余弦相似度排序。

建库发送书名、作者、类目和原简介给硅基流动。输入最多 440 个字符以适配 BGE 接口，SQLite 仍保留完整简介。向量缓存按文本与图书 ID 校验。短评来自原始数据，保留 source_url 供前端标注 NeoDB 数据来源。

在 A 的仓库运行 python -m data_pipeline.package_v2 可重新发布联调包。该命令用离线产物生成独立的演示库，附 3 个初始账号、书目、短评、离线预测、封面、向量和 docs/01～03。生成后会在独立目录校验 SQLite 表结构、统计、向量及接口降级行为。评分原始文件、私有配置与本地运行期间的收藏和对话留在项目本机。
