# v2.0 SQLite 联调

将联调包解压到独立目录。推荐引擎从 SQLite 同目录加载 data/recommend_candidates.npz。部署时请使用与候选文件配套的图书 work_id 和向量索引，更新后重启服务。若已有业务库，请保留其中的用户数据，联调可直接使用独立目录中的演示库。

同目录的 data/book_detail_tags.json 按 work_id 保存 DeepSeek 细标签，供首页补充候选和重排使用。升级三级标签时请同步 data_pipeline/standard_topics.py、data_pipeline/detail_tags.py 与 data/book_detail_tags.json 并重启服务。主类目保存在 SQLite，细标签原样保留，标准主题在启动时根据细标签和受控词表建立索引。B/C 的调用参数和响应结构不变。主类目、原简介和返回字段沿用 SQLite 契约。旧式候选和向量仍可单独使用，缺少细标签时按原有的类目偏好打分。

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
python -m data_pipeline.export_detail_tags --output data/intermediate/v2/book_detail_tags_raw.json
python -m data_pipeline.normalize_detail_tags --apply
python -m data_pipeline.build_topics
python -m data_pipeline.evaluate_topics
python -m data_pipeline.evaluate_fusion --compare-tags
python -m data_pipeline.evaluate_fusion --compare-fold-in
~~~

联调包和仓库已含处理后的标签。只有拥有原始 DeepSeek 归档的 A 需要重建标签。归一化保留原始备份，仅合并 detail_tags.py 中确认过的同义写法。普通重建不调用向量接口。可选的 `python -m data_pipeline.normalize_detail_tags --review` 会使用 BGE 缓存生成候选对照表 data/intermediate/v2/tag_normalization_report.json，缺少缓存时会调用向量接口。相似度阈值只影响待审核建议。明确指定硬科幻时，只有软科幻标签的书不会仅凭“科幻”获得主题加分，泛搜科幻仍可匹配两类。

首页先合并隐式 ALS 与共同阅读的候选。历史用户使用各自的训练记录生成候选，新账号可根据已有书架取得共同阅读候选。两路信号均可用时，协同分为 20% 隐式 ALS 和 80% 共同阅读。随后沿用 v2.0 的融合权重，结合书架向量、类目偏好和加权星级重排。候选文件缺失时，服务使用 SQLite 中的显式 ALS 推荐。显式模型的 RMSE 和 MAE 保存在原统计文件中，候选排序的留出集评估单独写入 data/intermediate/v2/fusion_recall_evaluation.json。

## 三级标签与离线对比

运行 `python -m data_pipeline.build_topics` 可导出 `data/book_topics.csv`，用 Excel 查看每本书的主类目、标准主题和细标签。它是在线规则的可读快照。编辑规则后重启引擎并重新导出即可，服务不读取 CSV。词表目前有 106 个主题。例如《三体》的主类目是中国文学，二级为科幻小说、宇宙探索和未来科技，三级保留硬科幻、外星文明、宇宙战争和科学幻想。主题可跨主类目，原始细标签间的区别仍然保留。

ALS 与向量均可用且命中有效标签时，原有 12% 偏好分平均分配给主类目、标准主题和细标签。没有有效标签时主类目使用全部偏好权重。其余降级策略沿用原有偏好总权重。书架每本书对同一标签或主题只投一票，重复搜索也去重。每层将各命中项的票数分别除以书架大小或搜索词条数的平方根，再乘以 `sqrt(50 / (50 + 覆盖图书数))` 降低宽泛主题的影响。每层按 `1 - exp(-总票分)` 计分，越多匹配加分越多，逐渐趋近 1。50 是平滑参数。标准主题与细标签各占一半，书架和搜索均有有效匹配时分别占 75% 和 25%。接口只显示一条推荐理由，其余匹配仍参与排序。

`python -m data_pipeline.evaluate_topics` 在相同训练集、测试集和书架上比较仅主类目、旧版最高分匹配、新版多标签综合计分。三个方案保留协同和 BGE 语义推荐。输出为 `data/intermediate/v2/three_level_evaluation.json`，分别报告历史用户、隐藏用户映射但保留已训练物品因子的模拟新用户的 Top-20 和 Top-30 指标。无真实搜索日志，评估只使用书架。`matched_pairs` 统计测试目标被标签信号覆盖的数量，最终推荐命中需另看 `hits` 和 `users_hit`。

没有 ALS 历史的书架用户领到的共同阅读候选较少，可补充最多 32 本匹配主题的书。export_detail_tags 使用本地归档中的旧 DeepSeek 书目，通过原始作品号 raw_id 对齐 work_id，仅导出细标签。细标签的对照评估独立写入 data/intermediate/v2/fusion_tags_evaluation.json。

新版候选文件还保存了与 work_id 对齐的隐式 ALS 图书因子。缺少历史用户映射时，首页把收藏当作正反馈，固定图书因子，使用 NumPy 拟合一个临时用户向量并生成最多 96 本个人候选。后端依旧传 shelf_book_ids，SQLite 表与响应字段沿用 v2.0。策略字段反映当前有无 ALS 分数，has_als_profile 字段继续表示是否有离线历史画像。旧版文件没有图书因子时，书架继续走共同阅读和向量路线。新用户对照评估将同一测试集中的用户统一视为无历史账号，仅根据训练期书架推断兴趣，结果写入 data/intermediate/v2/fold_in_evaluation.json。

当前批次的 ratings.csv 有 115,803 条训练评分和 6,670 条测试评分，短评 6,628 条。Spark 统计来自这批已过滤的 CSV，total_works 为 2,025，excluded_non_book_count 为 0。类目分布按契约保留「影视音乐」的零计数。0 星表示无训练评分，评分直方图统计有训练评分的 1,925 本图书。没有 ALS 因子的图书按同类和贝叶斯分顺序补足相似书，similarity 为 0，表示没有 ALS 相似度证据。其他相似书以 ALS 物品因子的余弦相似度排序。

建库发送书名、作者、类目和原简介给硅基流动。输入最多 440 个字符以适配 BGE 接口，SQLite 仍保留完整简介。向量缓存按文本与图书 ID 校验。短评来自原始数据，保留 source_url 供前端标注 NeoDB 数据来源。

在 A 的仓库运行 python -m data_pipeline.package_v2 可重新发布联调包。该命令用离线产物生成独立的演示库，附 3 个初始账号、书目、短评、离线预测、封面、向量和 docs/01～03。生成后会在独立目录校验 SQLite 表结构、统计、向量及接口降级行为。评分原始文件、私有配置与本地运行期间的收藏和对话留在项目本机。
