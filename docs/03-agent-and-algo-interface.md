# 03 — Agent 与推荐检索内部模块契约

本文件锁定 **A ↔ B**、**A ↔ C**、**B ↔ C** 之间的 Python 函数签名、Tool Calling Schema、System Prompt 规范与降级策略。所有模块严禁引用 `pyspark`。

---

## 一、A 暴露给 B / C 的模块：`data_pipeline/recommender.py`

### 类定义与初始化
```python
class BookSearchEngine:
    def __init__(
        self,
        db_path: str = "data/library.db",
        vectors_path: str = "data/book_vectors.npy",
        book_id_map_path: str = "data/book_id_map.json",
    ) -> None:
        """
        加载 SQLite 路径与向量矩阵（若向量文件或 EMBEDDING_API_KEY 缺失，
        不抛异常，记录 warnings 并置 vectors_loaded = False，自动降级为关键词检索）。
        """
```

> 关键要求：
> - 向量矩阵加载后强制确保 `dtype=float32` 并执行 L2 归一化；
> - 语义检索与用户画像推荐调用 Embedding API 时，必须读取环境变量 `EMBEDDING_API_KEY`、`EMBEDDING_BASE_URL`（默认 `https://api.siliconflow.cn/v1`）、`EMBEDDING_MODEL`（默认 `BAAI/bge-large-zh-v1.5`）；
> - 在线查询单条文本时建议加 `timeout=8.0`，超时或报错立即平滑降级为关键词/标签召回。

### 方法 1：`search_books`（供 Agent 工具 & `/api/books/search` 共用）
```python
def search_books(
    self,
    query: str = "",
    category: str | None = None,
    tags: list[str] | None = None,
    author: str | None = None,
    min_rating: float | None = None,
    top_k: int = 8,
    mode: str = "hybrid",  # "hybrid" | "keyword"
) -> list[dict]:
    """
    返回 BookCard 字典列表（含 match_score），字段严格匹配 docs/02-api-contract.md：
    id, title, author, publisher, publish_year, rating, rating_count,
    weighted_score, category, tags(list[str]), summary, cover_url, match_score
    """
```

**混合检索融合规则（推荐方案，简单稳健）**：
1. 先用 SQL 过滤硬条件：`category`（精确）、`author`（`LIKE`）、`min_rating`（`>=`）、`tags`（可选子串匹配，如全部过滤为空则自动放宽 `tags`）。
2. **关键词路（`kw_score`）**：对 `title / author / tags / summary` 做关键词匹配，命中书名权重最高（1.0），标签/作者次之（0.7），简介（0.4），结合归一化后的 `weighted_score` 得 `0~1` 分。
3. **语义向量路（`vec_score`）**：仅当 `mode == "hybrid"`、非空 `query` 且 `vectors_loaded == True` 时，调 `BAAI/bge-large-zh-v1.5` 将 `query` 转为归一化向量 `q_vec`，计算 `scores = book_vecs @ q_vec`（NumPy 毫秒级点积）。
4. **融合排序**：
   $$\text{final\_score} = 0.65 \times \text{vec\_score} + 0.25 \times \text{kw\_score} + 0.10 \times \frac{\text{weighted\_score}}{10}$$
   若向量路不可用，自动切换为 `mode_used="keyword"`，按 `0.75 * kw_score + 0.25 * (weighted_score / 10)` 排序。

### 方法 2：`recommend_for_user`（供 `/api/books/recommendations` 调用）
```python
def recommend_for_user(
    self,
    user_id: int,
    shelf_book_ids: list[int],
    recent_queries: list[str],
    limit: int = 12,
    exclude_ids: set[int] | None = None,
) -> dict:
    """
    返回值：
    {
        "strategy": "hybrid_vector_tag" | "tag_keyword" | "cold_start_popular",
        "profile_summary": {
            "shelf_count": int,
            "top_tags": list[str],          # 最多 5 个高频偏好标签
            "recent_queries": list[str],    # 最多 5 条近期搜索词
        },
        "books": list[dict],                # BookCard 列表（含 match_score 与中文 reason）
    }
    """
```

**推荐算法逻辑**：
1. 若 `shelf_book_ids` 和 `recent_queries` 均为空 → 走 **冷启动**：按 `weighted_score DESC` 返回未在 `exclude_ids` 中的前 `limit` 本书，`strategy="cold_start_popular"`。
2. **兴趣向量合成（向量可用时）**：
   - 取 `shelf_book_ids` 对应书库向量均值 `u_shelf`；
   - 若有 `recent_queries`（取最近 3~5 条拼接），调 Embedding API 得 `u_query`；
   - 合成用户向量：$u = \text{normalize}(0.75 \cdot u_{\text{shelf}} + 0.25 \cdot u_{\text{query}})$（若只有其一则取该向量）。
3. **标签权重加成**：统计书架书目中每个 `tag` 出现频率（归一化）及主类目偏好；候选书排除 `shelf_book_ids ∪ exclude_ids`。
4. 综合得分：`0.70 * cos(u, v_book) + 0.20 * tag_overlap + 0.10 * (weighted_score / 10)`。
5. 为每本推荐书生成简短可解释的 `reason`（如 `"与你收藏的《三体》语义相近"` 或 `"匹配你的偏好标签「太空歌剧」"`）。

### 方法 3：`get_rankings`（供 `/api/books/rankings` 调用）
```python
def get_rankings(
    self,
    rank_type: str = "weighted",  # "weighted" | "rating" | "popular"
    category: str | None = None,
    limit: int = 20,
) -> list[dict]:
    """
    weighted -> ORDER BY weighted_score DESC, rating_count DESC
    rating   -> ORDER BY rating DESC, rating_count DESC（建议加 rating_count >= 50 过滤冷门噪音）
    popular  -> ORDER BY rating_count DESC, rating DESC
    """
```

---

## 二、B 暴露给 C 的模块：`agent/engine.py`

### 核心函数签名
```python
def run_agent(
    user_id: int,
    user_message: str,
    use_profile: bool,
    user_profile: dict | None,
    chat_history: list[dict],
    last_recommended_books: list[dict] | None,
    search_engine: object,       # 满足 search_books(...) 方法（便于 Mock 单测）
    db_callbacks: dict,          # {"get_book_detail": fn, "add_to_shelf": fn}
    max_steps: int = 5,
) -> dict:
```

### 输入参数约定
- `user_profile`（当 `use_profile=True` 时由 C 查库传入，否则传 `None`）：
  ```python
  {
      "username": "科幻硬核控",
      "shelf_titles": ["三体", "沙丘", "基地", "银河帝国", "火星救援"],
      "top_tags": ["硬科幻", "太空歌剧", "宇宙文明"],
      "recent_queries": ["太空歌剧", "阿西莫夫"],
  }
  ```
- `chat_history`：最近 8~12 轮消息 `[ {"role": "user"|"assistant", "content": "..."} ]`（不含当前这条 `user_message`）。
- `last_recommended_books`：上一轮推荐过的书籍简表（带 1-based 序号），用于精准处理“把第二本加到书架”：
  ```python
  [{"index": 1, "id": 204, "title": "三体"}, {"index": 2, "id": 205, "title": "基地"}]
  ```
- `db_callbacks`：
  - `get_book_detail(book_id: int) -> dict | None`：返回完整图书 dict，不存在返回 `None`。
  - `add_to_shelf(user_id: int, book_id: int, source: str = "agent") -> dict`：返回 `{"book_id": int, "title": str, "action": "added" | "already_exists"}`；书不存在时抛 `ValueError` 或返回 `{"error": "book_not_found"}`。

### 返回字典约定（与 `POST /api/chat` 一一对应）
```python
{
    "reply": str,                        # 面向用户的自然语言回复（非空）
    "ask_user": dict | None,             # None 或 {"question": str, "options": list[str]}
    "recommended_books": list[dict],     # 带 index (1-based) 的 BookCard 列表，最多 5 本
    "shelf_updated": list[dict],         # [{"book_id": int, "title": str, "action": "added"|"already_exists"}]
    "tool_trace": list[dict],            # [{"tool": str, "args": dict, "summary": str}]
    "used_profile": bool,                # 实际是否注入了用户画像（use_profile 且 user_profile 非空）
}
```

---

## 三、4 个 Tool Calling 精确 JSON Schema（OpenAI / DeepSeek 格式）

`agent/tools.py` 必须严格定义以下 4 个工具：

```python
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_books",
            "description": "在图书馆书库中检索图书。支持自然语言语义检索、分类过滤、标签与最低评分过滤。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索关键词或自然语言需求描述，如 '宏大但不压抑的科幻' 或 '操作系统经典'"
                    },
                    "category": {
                        "type": "string",
                        "description": "可选，限定 12 个主类目之一：计算机/文学小说/科幻奇幻/历史传记/心理成长/哲学宗教/经济理财/社会科学/自然科学/商业管理/艺术设计/生活科普"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "可选，标签关键词列表"
                    },
                    "author": {
                        "type": "string",
                        "description": "可选，作者名关键词"
                    },
                    "min_rating": {
                        "type": "number",
                        "description": "可选，最低评分（0~10）"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "可选，返回数量，默认 5，最大 10"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_book_detail",
            "description": "根据 book_id 查询某本书的完整简介、评分、出版社、标签，用于在推荐前核验或回答细节追问。",
            "parameters": {
                "type": "object",
                "properties": {
                    "book_id": {"type": "integer", "description": "书库中的图书 ID"}
                },
                "required": ["book_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ask_user",
            "description": "当用户需求模糊（如仅说'想看点有意思的'或'随便推荐几本'）且缺少题材/风格/情绪偏好时调用，向用户展示可点击选项卡片进行追问。调用后本轮立即结束等待用户回答。",
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {"type": "string", "description": "简短友好的追问问题"},
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 2,
                        "maxItems": 4,
                        "description": "2 到 4 个简短可点击选项（每个不超过 12 个字）"
                    }
                },
                "required": ["question", "options"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_shelf",
            "description": "将指定图书加入当前用户的收藏书架。当用户明确表达'把第N本加到书架'或'收藏《xxx》'时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "book_id": {"type": "integer", "description": "目标图书的真实 book_id（必须来自上下文中的候选/推荐列表，严禁猜测编造）"}
                },
                "required": ["book_id"]
            }
        }
    }
]
```

---

## 四、System Prompt 核心规则规范（`agent/prompts.py`）

System Prompt 必须包含以下 5 条核心约束：

1. **角色定位**：专业、亲切、克制的图书馆 AI 导读员，只推荐书库中真实检索到的书，**严禁凭记忆编造书库外或不存在的 `book_id` / 书名**。
2. **需求澄清（追问规则）**：当用户需求过于宽泛模糊、无明确主题或情绪方向时，优先调用 `ask_user` 提供 2~4 个简短选项；若用户已明确提出书名、作者、题材、场景，或刚刚回答过追问，则直接调用 `search_books` 推荐。
3. **隐私画像注入模板（二选一）**：
   - 当 `use_profile=True` 且 `user_profile` 非空：
     ```text
     [用户画像参考 - 仅用于排序与过滤，请勿生硬复述"我看到你收藏了xxx"]
     - 书架已收藏：{shelf_titles}
     - 高频偏好标签：{top_tags}
     - 近期搜索关键词：{recent_queries}
     尽量优先推荐符合偏好但尚未收藏的新书。
     ```
   - 当 `use_profile=False` 或画像为空：
     ```text
     [隐私提示] 用户未开启个性化记忆，请仅根据当前对话需求进行客观推荐，不要猜测用户过往偏好。
     ```
4. **“把第 N 本加到书架”精准映射**：
   - 在 System Prompt 末尾注入 `last_recommended_books`（若有）：
     ```text
     [上一轮已向用户展示的推荐书籍编号映射]
     第 1 本 -> book_id=204《三体》
     第 2 本 -> book_id=205《基地》
     当用户说"把第二本加到书架"或"收藏刚才那本《基地》"时，请直接调用 add_to_shelf(book_id=205)。
     ```
5. **推荐输出质量**：给出 2~5 本精选结果，用简明中文说明每本书的看点和推荐理由（前端会自动同步渲染书本卡片与“加入书架”按钮）；`add_to_shelf` 执行成功后明确告知用户哪本书已加入书架。

---

## 五、循环控制与异常降级策略

1. **最大工具轮次**：`max_steps = 5`，若达到上限仍未得出最终文本回复，则强制以已有结果汇总一条友好回复，严禁无限循环。
2. **`ask_user` 短路**：一旦模型调用了 `ask_user`，**立即终止循环**，不执行其他搜索，直接把 `question` 与 `options` 打包返回给前端（`reply` 默认可取 `question` 或模型同步输出的过渡文本）。
3. **防幻觉校验**：`add_to_shelf` 执行前，必须通过 `db_callbacks["get_book_detail"](book_id)` 确认 `book_id` 真实存在；`recommended_books` 仅从本轮 `search_books` / `get_book_detail` 真实返回结果中收集，按最终回复中出现的书名优先排序（或取 Top 3~5），并自动赋 `index = 1, 2, 3...`。
4. **API 异常兜底**：DeepSeek API 超时/鉴权失败/限流时，捕获异常，返回 `reply="AI 导读服务暂时繁忙，请稍后再试，或先使用顶部搜索框查找图书。"`、`ask_user=None`、`recommended_books=[]`、`shelf_updated=[]`，绝不让后端 500 崩溃。
