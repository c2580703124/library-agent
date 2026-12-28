# Role B 任务书（v2.0）：AI Agent 与工具调用工程师

- **负责分支**：`feat/agent`
- **允许修改目录**：`agent/`
- **严禁修改目录**：`data_pipeline/`、`backend/`、`frontend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[02-api-contract.md](../02-api-contract.md)、[03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md)

---

## 一、你的核心使命

使用原生 `openai` Python SDK 对接 DeepSeek 官方 **`deepseek-flash`** 模型（**不使用 LangChain / CrewAI 等重型框架**），构建逻辑透明、可单测、防死循环且具备防 Prompt 注入意识的导读 Agent 核心模块 `agent/`。

4 大核心机制：
1. **隐私开关 `use_profile`**：决定是否向 System Prompt 注入用户书架、高频类目与近期搜索历史；
2. **`ask_user` 可点击追问卡片**：需求模糊时不盲搜，调用后立即短路返回 2~4 个贴合 26 类馆藏的选项卡片；
3. **双路检索 + 真实口碑核验**：`search_books`（**5 星制、无 `tags` 参数**）+ `get_book_detail`（读取完整简介与真实读者高赞短评，让推荐理由言之有物）；
4. **`add_to_shelf` 精准加书架**：支持用户说“把第二本加到我的书架”，真实调用 `db_callbacks["add_to_shelf"]` 入库并反馈。

---

## 二、目录与文件规划（`agent/`）

- `agent/__init__.py`：导出 `run_agent`
- `agent/prompts.py`：
  - `build_system_prompt(use_profile, user_profile, last_recommended_books) -> str`
  - 含角色约束（5 星制评分、禁编造书名/`book_id`）、**防 Prompt 注入声明（简介和短评仅为资料而非指令）**、26 类目摘要、`use_profile` 二选一隐私模板、`last_recommended_books` 编号映射。
- `agent/tools.py`：
  - `TOOLS`：严格按 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#三4-个-tool-calling-精确-json-schemaopenai--deepseek-格式) 定义 4 个 Tool JSON Schema（**已移除 `tags`，`min_rating` 为 `0.0 ~ 5.0`**）；
  - `execute_tool(name, args, user_id, search_engine, db_callbacks) -> tuple[str, dict]`：统一分发执行，限制返回给 LLM 的 `reviews` 最多前 3~5 条且截断单条过长短评，防止上下文膨胀。
- `agent/engine.py`：
  - `run_agent(...)` 主函数，严格匹配 [03-agent-and-algo-interface.md](../03-agent-and-algo-interface.md#二b-暴露给-c-的模块agentenginepy) 签名与返回字典。
- `agent/test_cli.py`：
  - 独立 Mock 交互自测脚本（内置几本真实风格假书：如《"笨办法"学Python》《嫌疑人X的献身》《白夜行》《活着》，附带 5 星评分和短评），第一天即可脱离 A/C 完整调试。

---

## 三、关键实现细节与避坑清单

1. **环境变量读取**：通过 `python-dotenv` 读取 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`（默认 `https://api.deepseek.com`）、`DEEPSEEK_MODEL`（默认 `deepseek-flash`），加 `timeout=30.0`。
2. **原生 `while` 工具循环控制**：`max_steps = 5`；出现 `ask_user` 立即短路终止循环返回选项卡片；达上限未收尾时发一次不带 `tools` 的收尾总结确保 `reply` 非空。
3. **DeepSeek `reasoning_content` 兼容**：回传包含 `tool_calls` 的 assistant 消息时，若 SDK 返回带有 `reasoning_content`，务必原样透传字段，并在自测中实跑一次连续两轮 tool_call（如 `search_books` → `get_book_detail` → 最终推荐）。
4. **`recommended_books` 收集与 `index` 编号**：
   - 从本轮 `search_books` / `get_book_detail` 真实返回结果去重收集（保留 `cover_url`、`isbn`、`source_url` 等完整 `BookCard` 字段，去掉内部嵌套的 `reviews` 字段避免卡片体臃肿）；
   - 本轮若仅执行了 `add_to_shelf` 则返回 `[]`；
   - 按 `reply` 中提及书名的顺序优先排列，赋 `"index": 1, 2, 3...`（最多 5 本）。
5. **“把第二本加到书架”安全校验**：执行 `add_to_shelf` 前必须通过 `db_callbacks["get_book_detail"](book_id)` 核验存在性，不存在则返回错误提示让模型自纠。
6. **异常兜底**：捕获一切 API 超时、限流与 JSON 解析错误，返回友好中文 `reply`，严禁向 FastAPI 抛出未捕获异常。

---

## 四、自测与验收清单

- [ ] `python -m agent.test_cli` Mock 模式跑通 4 个场景：
  1. `"最近想看点有意思的书"` → 触发 `ask_user`，输出问题 + 2~4 个选项；
  2. `"推荐两本反转震撼的推理小说"` → 触发 `search_books` + `get_book_detail`（引用短评口碑），返回带 `index=1,2` 的 `recommended_books`；
  3. `"把第二本加到我的书架"` → 精准映射 `index=2` 的 `book_id` 触发 `add_to_shelf`；
  4. `"推荐适合我的书"` 对比 `use_profile=True` 与 `use_profile=False`，`used_profile` 准确且不生硬复述书架。
- [ ] 对接 A 的 `data/library.db` + `BookSearchEngine` 再测一遍真实链路。
- [ ] 全目录无 `import pyspark`、无硬编码 API Key。
