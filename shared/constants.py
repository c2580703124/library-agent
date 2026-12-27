"""全局共享常量与默认配置（严格对应 AGENTS.md 与 docs/01-data-schema.md）。"""

from __future__ import annotations

import os

# 12 个统一主类目枚举（books.category 唯一合法取值）
BOOK_CATEGORIES: tuple[str, ...] = (
    "计算机",
    "文学小说",
    "科幻奇幻",
    "历史传记",
    "心理成长",
    "哲学宗教",
    "经济理财",
    "社会科学",
    "自然科学",
    "商业管理",
    "艺术设计",
    "生活科普",
)

# 3 个预置演示账号规范
DEMO_USERS: tuple[dict, ...] = (
    {
        "id": 1,
        "username": "科幻硬核控",
        "persona": "偏爱硬科幻、宇宙文明与宏大叙事",
        "seed_categories": ("科幻奇幻",),
        "seed_queries": ("太空歌剧", "阿西莫夫"),
    },
    {
        "id": 2,
        "username": "计算机学习者",
        "persona": "关注操作系统、算法与工程实践",
        "seed_categories": ("计算机",),
        "seed_queries": ("计算机系统", "机器学习"),
    },
    {
        "id": 3,
        "username": "人文历史读者",
        "persona": "喜欢文学经典、历史传记与社会观察",
        "seed_categories": ("历史传记", "文学小说"),
        "seed_queries": ("中国近代史", "人物传记"),
    },
)

# LLM 与 Embedding 默认配置
DEFAULT_DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEFAULT_DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")
DEFAULT_EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "https://api.siliconflow.cn/v1")
DEFAULT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-large-zh-v1.5")
EMBEDDING_DIM = 1024

# 默认数据文件路径（相对仓库根目录）
DEFAULT_DB_PATH = os.getenv("DB_PATH", "data/library.db")
DEFAULT_VECTORS_PATH = os.getenv("VECTORS_PATH", "data/book_vectors.npy")
DEFAULT_BOOK_ID_MAP_PATH = os.getenv("BOOK_ID_MAP_PATH", "data/book_id_map.json")
DEFAULT_SPARK_ANALYTICS_PATH = os.getenv("SPARK_ANALYTICS_PATH", "data/spark_analytics.json")
