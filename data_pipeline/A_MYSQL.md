# A 的 MySQL 交付说明

所有命令从项目根目录运行。现有书库是 library_agent，按清洗后的 2,025 部作品运行，保留原编号。历史用户和网站账号分开。book_metadata.source_record 与 data/recommend 保留原始介绍和粗主题，books 表提供新的分类、标签、短简介。data/intermediate/books_ai.csv 的 model 标出来源，deepseek-flash 表示接口返回，local 表示按原书资料补录。本批 2,025 本均为 deepseek-flash，历史 85 条本地补录已全部替换。data_pipeline/local_labels.jsonl 只供缺失缓存时人工选择备用。

## 日常演示

```powershell
python -m data_pipeline.demo_recommender --mysql
python -m data_pipeline.user_profile --verify-db
python -m unittest data_pipeline.test_recommender
```

本地未配置 MySQL 密码时前两条命令会提示安全输入。B、C 参照 BC_QUICKSTART.md 配置 MySQL。不要共享密钥或包含历史用户数据的备份。联调包中的 library_catalog.sql 只用于空库。

## 缓存与补跑

保留 data/intermediate/deepseek 里的成功缓存、etl_2025.jsonl 和 mysql_published.jsonl。使用同一批数据和提示词时，下列命令跳过已验证条目。当前缓存完整，无需再调用接口。在本地环境设置 DEEPSEEK_API_KEY，或在命令提示时输入。只需重用当前补录内容时把 --single 换成 --local，无需请求 DeepSeek。失败时以成功缓存为准，重新运行即可。

```powershell
python -m data_pipeline.llm_enrich --single
```

## 重新发布

补跑成功后按顺序执行，每一步确认成功再往下走。若从现有清洗 CSV 重新开始，在打标之前运行 spark-submit data_pipeline/spark_etl.py。首次在空 MySQL 实例建库时，在打标完成后先运行 python -m data_pipeline.build_mysql 和 python -m data_pipeline.import_ratings。已有库通过 --apply 做事务更新，更新前备份，校验通过才提交。若改变了书库或提示词，需核对缓存与旧版本。

```powershell
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/spark_analytics.py
python -m data_pipeline.llm_enrich --apply
python -m data_pipeline.build_embeddings
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/user_profile.py
python -m data_pipeline.user_profile --verify-db
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/als_recommend.py
spark-submit --master "local[4]" --driver-memory 2g data_pipeline/hybrid_recommend.py
python -m data_pipeline.demo_recommender --mysql
```

生成向量时使用本机 EMBEDDING_API_KEY。联调包和 SQL 导出是静态副本，重跑后需重新导出三张书目表，更新包中的书目、统计、相似书和向量，再重启推荐引擎。

## 评估口径

历史画像的 favorite_tags 统计训练集中四星以上图书的全部细标签。recent_ratings.topic 和 historical_users.liked_tags 保留原数据的粗主题。混合排序使用粗主题与新主类目计算偏好，TF-IDF 同时使用新标签和简介。离线排序只读训练数据，在线向量检索使用硅基流动 BGE。离线测试集指标见 data/hybrid/comparison.csv，不代表在线检索或点击率。
