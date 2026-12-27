# Role B 任务书：AI Agent 与工具调用工程师

- **负责分支**：`feat/agent`
- **允许修改目录**：`agent/`
- **严禁修改目录**：`data_pipeline/`、`backend/`、`frontend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[02-api-contract.md](../02-api-contract.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的核心使命

使用原生 `openai` Python SDK 对接 DeepSeek 官方 **`deepseek-flash`** 模型（**不使用 LangChain / CrewAI 等重型框架**），构建逻辑透明、可单测、防死循环的导读 Agent 核心模块 `agent/`。

你需要高质量落地 4 大亮点机制：
1. **隐私开关 `use_profile`**：决定是否向 System Prompt 注入用户书架收藏与近期搜索历史；
2. **`ask_user` 可点击追问卡片**：用户需求模糊时不盲搜，调用 `ask_user` 工具立即结束本轮，返回 2~4 个可点击选项；
3. **双路检索 + 详情核验**：调用 `search_books` 混合检索并按需 `get_book_detail` 复核；
4. **`add_to_shelf` 精准加书架**：支持用户说“把第二本加到书架”“收藏刚才那本《基地》”，调用 `db_callbacks["add_to_shelf"]` 真实写入数据库并回报状态。

---

## 二、目录与文件规划（`agent/`）

- `agent/__init__.py`：导出 `run_agent`
- `agent/prompts.py`：
  - `build_system_prompt(use_profile, user_profile, last_recommended_books) -> str`
  - 包含：角色约束（防编造书名/ID）、追问时机判断、12 主类目清单、`use_profile` 二选一隐私模板、`last_recommended_books` 编号映射（`第 1 本 -> book_id=xxx《yyy》`）。
- `agent/tools.py`：
  - `TOOLS`：严格按 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#三4-个-tool-calling-精确-json-schemaopenai--deepseek-格式) 定义 4 个 Tool JSON Schema；
  - `execute_tool(name, args, user_id, search_engine, db_callbacks) -> tuple[str, dict]`：统一分发执行工具调用，返回给 LLM 的 JSON 字符串以及用于追踪/收集的结构化副作用数据（`trace_item`、`books_found`、`shelf_event`、`ask_user_payload`）。
- `agent/engine.py`：
  - `run_agent(...)` 主函数，严格匹配 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#二b-暴露给-c-的模块agentenginepy) 签名与返回字典。
- `agent/test_cli.py`：
  - **独立 Mock 交互自测脚本**（不依赖 A 的向量库、不依赖 C 的 FastAPI，直接用内置假书库 Mock 跑多轮 CLI 对话），方便你第一天就能独立调试 Prompt 和工具调用链！

---

## 三、关键实现细节与避坑清单

1. **环境变量读取**：
   - 使用 `python-dotenv`（兼容调用方已加载的情况），读取 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`（默认 `https://api.deepseek.com`）、`DEEPSEEK_MODEL`（默认 `deepseek-flash`）；
   - 设置合理 `timeout=30.0`，防止网络异常卡死后端请求。
2. **原生 `while` 工具循环控制**：
   - `max_steps = 5`；
   - 每次调 `client.chat.completions.create(model=..., messages=..., tools=TOOLS, tool_choice="auto")`；
   - 如果 `msg.tool_calls` 为空，则直接结束循环并返回 `msg.content` 作为 `reply`；
   - 如果存在 `tool_calls`，**先检查是否包含 `ask_user`**：一旦出现 `ask_user`，解析 `question` 和 `options`（裁剪为 2~4 个字符串），**立即终止循环并返回**，不要继续调其它工具；
   - 其他工具执行完后，按 OpenAI 格式把 assistant 的 tool_calls 消息和每条 `{"role": "tool", "tool_call_id": ..., "content": ...}` 追加进 `messages`，继续下一轮。
   - 达到 `max_steps` 仍未收尾时，额外发一次不带 `tools` 的收尾请求（或整理已搜到的书籍返回友好摘要），保证永远返回非空 `reply`。
3. **处理 DeepSeek `reasoning_content` 兼容问题（重要）**：
   - `deepseek-flash` 可能在 `message` 中附带 `reasoning_content`。在多轮 tool call 回传历史 `assistant` 消息时，若库对象转换后丢失或字段报错，请手动构造干净的 dict：`{"role": "assistant", "content": msg.content or "", "tool_calls": [...]}`（若当前版本 API 要求保留 `reasoning_content`，则按 SDK 返回原样透传 `getattr(msg, "reasoning_content", None)`），务必在自测中跑通一次两轮连续 tool_call 验证！
4. **`recommended_books` 收集与 `index` 编号规则**：
   - 维护本轮工具返回的所有真实图书字典（以 `book_id` 去重）；
   - 若本轮发生了 `add_to_shelf` 且未进行新搜索，`recommended_books` 返回空列表 `[]`；
   - 若本轮进行了 `search_books`，筛选出模型最终 `reply` 中提及书名的书优先排在前面（若未直接匹配书名则取检索分数最高的 Top 3~5），并按顺序补齐 `"index": 1, 2, 3...`；
   - 确保返回对象包含前端渲染卡片所需全部字段（`index, id, title, author, publisher, publish_year, rating, rating_count, weighted_score, category, tags, summary, cover_url, match_score`）。
5. **“把第二本加到书架”安全校验**：
   - 即使模型误传了一个不存在的 `book_id`，`execute_tool` 也必须先调 `db_callbacks["get_book_detail"](book_id)` 核验存在性；不存在则返回 `{"error": "书库中未找到该 book_id，请确认上一轮推荐编号"}` 让模型自纠，绝不写脏数据。
6. **异常兜底**：
   - 任何 API 调用异常/JSON 解析失败都必须捕获，返回符合契约的兜底字典（带友好的中文 `reply`），严禁未捕获异常穿透到 FastAPI。

---

## 四、自测与验收清单

- [ ] 用 `python -m agent.test_cli` 在 **Mock 模式**下完整跑通 4 个场景：
  1. 输入 `"最近想看点有意思的书"` → 触发 `ask_user`，输出问题 + 2~4 个选项卡片，`recommended_books == []`；
  2. 选定 `"硬核科幻"`（或输入 `"推荐两本像《三体》一样宏大的科幻"`）→ 触发 `search_books`，返回带 `index=1,2...` 的 `recommended_books` 与非空 `tool_trace`；
  3. 紧接着输入 `"把第二本加到我的书架"` → 准确识别 `last_recommended_books` 中 `index=2` 对应的 `book_id`，触发 `add_to_shelf`，`shelf_updated` 返回 `[{"book_id": ..., "title": ..., "action": "added"}]`；
  4. 对比同一句 `"推荐两本适合我的书"` 在 `use_profile=True` 与 `use_profile=False` 下的表现：`used_profile` 布尔值准确对应，开启时能潜移默化结合画像而不生硬背诵。
- [ ] 对接 A 提供的 100 本样例包 `BookSearchEngine` 再次跑通上述流程。
- [ ] 全目录无 `import pyspark`、无硬编码 API Key。
