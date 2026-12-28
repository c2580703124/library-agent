"""全局共享常量与默认配置（v2.0：严格对应 recommend 数据集与 AGENTS.md）。"""

from __future__ import annotations

import os

# 26 个官方非空主类目（来自 works.csv 的 primary_tag，按数量降序排列）
BOOK_CATEGORIES: tuple[str, ...] = (
    "编程",
    "青春文学",
    "推理",
    "投资",
    "中国文学",
    "经典名著",
    "绘本漫画",
    "用户体验设计",
    "文学评论",
    "武侠小说",
    "散文随笔",
    "外国文学",
    "传记回忆录",
    "历史文化",
    "生活方式",
    "旅行纪实",
    "心理学",
    "哲学美学",
    "人际沟通",
    "科普",
    "诗歌",
    "影视音乐",
    "悬疑惊悚",
    "社会文化",
    "家庭教育",
    "经济学",
)

# 首页快捷筛选展示的头部 8 大热门类目
FEATURED_CATEGORIES: tuple[str, ...] = (
    "编程",
    "青春文学",
    "推理",
    "投资",
    "中国文学",
    "经典名著",
    "绘本漫画",
    "用户体验设计",
)

# 评分制（5 星制）
RATING_MIN = 0.0
RATING_MAX = 5.0

# 3 个映射自 users.csv / ratings.csv 真实历史的演示账号
DEMO_USERS: tuple[dict, ...] = (
    {
        "id": 1,
        "dataset_user_id": 865,
        "username": "编程与投资读者",
        "persona": "偏爱编程技术、投资理财与经典名著（真实用户 #865）",
        "liked_tags": "编程|投资|经典名著",
        "seed_queries": ("Python 编程", "价值投资"),
    },
    {
        "id": 2,
        "dataset_user_id": 1436,
        "username": "推理悬疑迷",
        "persona": "钟爱推理悬疑、经典名著与武侠小说（真实用户 #1436）",
        "liked_tags": "推理|经典名著|武侠小说",
        "seed_queries": ("东野圭吾", "密室推理"),
    },
    {
        "id": 3,
        "dataset_user_id": 1262,
        "username": "中国文学读者",
        "persona": "偏爱中国文学、经典名著与深度叙事（真实用户 #1262）",
        "liked_tags": "中国文学|经典名著|推理",
        "seed_queries": ("余华", "中国现当代文学"),
    },
)

# LLM 与 Embedding 默认配置
DEFAULT_DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEFAULT_DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
DEFAULT_EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "https://api.siliconflow.cn/v1")
DEFAULT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
EMBEDDING_DIM = 1024

# 默认数据集与生成物路径（相对仓库根目录）
DEFAULT_RECOMMEND_DATA_DIR = os.getenv("RECOMMEND_DATA_DIR", "data/recommend")
DEFAULT_COVERS_DIR = os.getenv("COVERS_DIR", "data/recommend/covers")
DEFAULT_DB_PATH = os.getenv("DB_PATH", "data/library.db")
DEFAULT_VECTORS_PATH = os.getenv("VECTORS_PATH", "data/book_vectors.npy")
DEFAULT_BOOK_ID_MAP_PATH = os.getenv("BOOK_ID_MAP_PATH", "data/book_id_map.json")
DEFAULT_SPARK_ANALYTICS_PATH = os.getenv("SPARK_ANALYTICS_PATH", "data/spark_analytics.json")
