# 拾页 · 智能图书馆前端（Role D 使用文档）

> AI Agent 智能图书馆推荐平台的前端界面与答辩演示层。技术栈：**Vue 3.4 + Vite 5 + Tailwind CSS v3 + vue-router 4 + lucide-vue-next**。
> 本目录由 **Role D（前端界面与答辩演示）** 独占维护，仅修改 `frontend/`，不改动 `data_pipeline/`、`agent/`、`backend/` 与公共契约区。

---

## 一、30 秒跑起来

环境要求：**Node.js 18+**（本机实测 Node 22.23 / npm 10.9），无需 Java / Spark / Python。

```bash
cd frontend
npm install                    # 首次安装依赖（约 30 秒）
cp .env.example .env           # Windows 可手动复制；.env 已被 .gitignore 忽略，不会提交
npm run dev                    # 启动开发服务器
```

打开 <http://localhost:5173>。默认 `VITE_USE_MOCK=true`，**不依赖后端与数据集**即可走通全部 5 个页面与 AI 对话三种场景。

其他命令：

| 命令 | 作用 |
| --- | --- |
| `npm run dev` | 启动开发服务器（端口 5173，代理 `/api`、`/covers` 到 `http://localhost:8000`） |
| `npm run build` | 生产构建，产物输出到 `frontend/dist/`（已 gitignore） |
| `npm run preview` | 预览构建产物（注意：preview 不带 dev 代理，联调请用 `npm run dev`） |

---

## 二、Mock 与真实后端一键切换

切换逻辑在 `src/api/client.js` 顶部：

```js
const RAW_FLAG = import.meta.env.VITE_USE_MOCK
export const USE_MOCK = RAW_FLAG === undefined ? true : RAW_FLAG === 'true'
```

| `frontend/.env` 配置 | 行为 | 页面右上角提示 |
| --- | --- | --- |
| `VITE_USE_MOCK=true`（或未配置） | 全部 14 个接口走浏览器内 Mock（`src/api/mock/`） | 橙色「Mock 演示」 |
| `VITE_USE_MOCK=false` | 走相对路径 `/api/...`，由 Vite 代理到 FastAPI `http://localhost:8000` | 绿色「已连后端」 |

### 对接真实后端步骤（Day 2 联调）

1. 确认后端已启动（在仓库根目录执行 `uvicorn backend.main:app --reload --port 8000`，`/api/health` 可访问）。
2. 修改 `frontend/.env` 为 `VITE_USE_MOCK=false`（改完需**重启** `npm run dev`，Vite 只在启动时读取 `.env`）。
3. 刷新浏览器，右上角变为「已连后端」，**组件代码一行都不用改**。
4. 封面图通过 `/covers/<文件名>` 由后端 `StaticFiles` 提供，Vite 已配置 `/covers` 代理；`data/recommend/`（含 5 个 CSV、`audit/`、`README.md` 和 `covers/` 下 2,222 张真实封面）已放到仓库根目录，后端启动后真实封面即可显示（如 `/covers/1.jpg`、`/covers/981.webp`）。

> 约定：`src/` 内**没有任何 `http://localhost:8000` 硬编码**（可用 `grep -rn "localhost:8000" src/` 验证为空），后端地址只出现在 `vite.config.js` 的 proxy 配置中。

---

## 三、目录结构

```text
frontend/
├── .env.example              # VITE_USE_MOCK 模板（.env 本地私有、已 gitignore）
├── index.html                # 页面入口（中文标题与描述）
├── package.json              # 依赖与脚本
├── vite.config.js            # 端口 5173 + /api、/covers 代理 + @ 别名
├── tailwind.config.js        # 设计令牌：paper/ink/brand/amber 色板、字体、阴影、动画
├── postcss.config.js
└── src/
    ├── main.js               # 挂载 App + router + 全局样式
    ├── App.vue               # 布局外壳：Header + RouterView + Footer + 全局弹层 + Toast
    ├── style.css             # Tailwind 指令 + 组件类（.card/.btn/.chip/.input…）
    ├── router/index.js       # 5 个路由与页面标题
    ├── api/
    │   ├── client.js         # 14 个接口的唯一出口，按 VITE_USE_MOCK 分流
    │   └── mock/
    │       ├── catalog.js    # Mock 数据：57 本书、3 个演示用户、26 类目、短评、统计 JSON
    │       └── handlers.js   # 14 个接口的本地实现（推荐/搜索/榜单/书架/对话 3 场景）
    ├── store/app.js          # 全局状态：用户列表与切换、书架 ids 与角标、推荐刷新版本、Toast、详情弹层
    ├── utils/
    │   ├── category.js       # 26 类目常量、8 热门类目、每类目封面配色、策略与来源徽章文案
    │   └── format.js         # 星级/数字/封面路径等格式化
    ├── components/
    │   ├── AppHeader.vue         # 品牌 + 5 导航（书架计数角标）+ 账号切换器 + 新建昵称 + 模式徽标 + 移动端菜单
    │   ├── AppFooter.vue         # NeoDB 数据来源声明、技术栈、版权
    │   ├── StarRating.vue        # 5 星制只读星级（支持小数部分填充）
    │   ├── BookCover.vue         # 真实封面 <img> 优先；缺图/加载失败降级为按类目配色的精装书封
    │   ├── BookCard.vue          # 书卡：类目徽章、5 星评分与人数、两行简介、推荐理由、加书架、#N 角标
    │   ├── BookDetailModal.vue   # 详情弹层：简介、出版信息、NeoDB 原条目打开/复制、高赞短评、ALS 相似书
    │   ├── EmptyState.vue        # 空状态
    │   ├── SkeletonCard.vue      # 加载骨架
    │   └── ToastHost.vue         # 全局轻提示
    └── views/
        ├── HomeView.vue      # 首页发现：画像 Hero、8 热门类目 + 26 类下拉、三路推荐流、换一批
        ├── RankingsView.vue  # 榜单（加权/高分/热度 + 类目）+ PySpark 与 ALS 评估看板
        ├── SearchView.vue    # 智能搜索：混合/关键词模式、类目与最低星级筛选、示例词
        ├── ShelfView.vue     # 我的书架：来源徽章（seed/manual/agent）、筛选、移出
        └── ChatView.vue      # AI 导读舱：隐私开关、ask_user 选项卡、#1 #2 #3 书卡、绿色反馈条、tool_trace
```

---

## 四、5 个页面能做什么（答辩演示对应点）

| 路由 | 页面 | 关键能力 |
| --- | --- | --- |
| `/` | 首页发现 | 当前用户画像（书架数 / 偏好类目 / 近期搜索词）；策略徽章（`als_vector_hybrid` / `vector_category` / `als_only` / `category_keyword` / `cold_start_popular`）；**换一批**（累计 `exclude_ids`，排完一轮自动重置）；头部 8 热门类目胶囊 + 「全部 26 类」下拉（跳转搜索页并带入类目）；12 本书卡含 `reason` 可解释推荐 |
| `/rankings` | 榜单与 Spark 分析 | 三个榜单 Tab（贝叶斯加权 / 高分榜（评分数≥15）/ 热度榜）+ 26 类目筛选；**PySpark 看板**：4 张指标卡（2,025 本 / 122,540 条评分 / 5,000 用户 / 6,661 短评）、ALS 高亮卡（RMSE、MAE、有效评估行数、rank / maxIter / regParam / coldStartStrategy）、Top 12 类目分布、5 星制评分区间分布、高产作者 Top 10、出版年代趋势 |
| `/search` | 智能搜索 | 自然语言搜索框；`语义 + 关键词混合` / `纯关键词` 切换；26 类目与最低星级（3.0~4.5）过滤；示例词一键搜索；结果展示命中数与公式说明；带 `user_id` 搜索会写入搜索历史（首页近期搜索随之变化） |
| `/shelf` | 我的书架 | 三种来源徽章与计数筛选：`历史收藏 seed` / `手动收藏 manual` / `AI 助手添加 agent`；移除后角标与首页推荐实时刷新；空状态引导 |
| `/chat` | AI 导读舱 | `use_profile` 隐私开关（持久化到 localStorage）；思考中 loading；`ask_user` 可点击选项卡片；带 `#1 #2 #3` 角标的内嵌书卡（可直接加书架 / 看详情）；`shelf_updated` 绿色反馈条 + 右上角书架角标实时 +1；可折叠 `tool_trace`（工具名 + 参数 + 摘要 + 是否参考画像）；右侧栏展示当前画像、上一轮「第 N 本 → book_id」映射、四个工具说明；新开对话 |

公共组件要点：

- **`BookCover.vue`**：`<img :src="coverUrl" loading="lazy" @error="failed = true">` 优先；当 `cover_url` 为空或加载失败（404 / 无后端 / Mock 模式）时，自动渲染精装书封：按 26 个类目取渐变底色 + 书脊折痕 + 衬线书名 + 作者 + 星级 + 「拾页」书标，**永不裂图**。真实封面加载成功时也会叠加书脊阴影。
- **`BookDetailModal.vue`**：全局单例弹层（`store.openBook(id)` 打开，任意页面可用）；展示完整简介（含 `description_type`）、出版社 / 出版年 / ISBN / 归并版本数 / 数据来源、NeoDB 原条目**打开**与**复制链接**、高赞短评（按点赞降序 Top-5）、ALS 相似书 Top-6（点击可在弹层内切换到那本书）；支持 Esc / 点击遮罩关闭；`body` 滚动锁定。
- **`StarRating.vue`**：任何 0~5 分的小数都能正确渲染部分填充。

---

## 五、Mock 数据说明（`src/api/mock/`）

Mock 数据 100% 遵循 `docs/02-api-contract.md` 的字段与口径：**5 星制**、**26 个官方类目**、`cover_url` 一律为 `/covers/<文件名>`、`source_url` 保留 NeoDB 原条目形态。

- **57 本图书**：覆盖全部 26 个类目，`id` 使用真实 `work_id` 形态（允许跳号）；其中 `1`《"笨办法"学Python》、`42`《Python编程：从入门到实践》、`310`《嫌疑人X的献身》、`318`《白夜行》、`425`《活着》与 `docs/02` 示例及 B 的 Agent Mock 完全一致。
- **3 个演示用户**（同 `shared/constants.py`）：`1 #865 编程与投资读者`、`2 #1436 推理悬疑迷`、`3 #1262 中国文学读者`，各有 8 本 `seed` 初始书架与 2 条初始搜索词；可新建任意昵称的轻量账号（`dataset_user_id = null`，首页自动走冷启动策略）。
- **短评**：12 本书有手写的「高赞短评」；其余按评分档位生成通用短评，保证详情页与 Agent 引用永远有内容。
- **统计 JSON**：`analytics` 的 `als_metrics`（RMSE 0.8421 / MAE 0.6513 / 评估 6,420 行等）、26 类目分布（合计 2,025）、5 档评分区间（合计 2,025）、作者 Top 10、年代趋势均与契约结构一致，**仅作 Mock 展示**，真实数值以 A 产出的 `data/spark_analytics.json` 为准。

### 对话三种场景的触发方式（Mock）

| 你说的话 | 触发场景 | 表现 |
| --- | --- | --- |
| `最近想看点有意思的书` / `随便推荐` / `不知道看什么` | 场景 A：`ask_user` | 返回 4 个可点击方向选项，本轮不推荐书 |
| 点击任一选项，或 `推荐两本高口碑推理小说`、`推荐适合我的书` | 场景 B：检索并推荐 | `search_books` + `get_book_detail`，返回 1~2 本带 `#1 #2` 编号、`reason` 引用短评的书卡；会**优先避开已收藏**的书 |
| `把第二本加到我的书架` / `把第一本加到书架` / `收藏《书名》` | 场景 C：`add_to_shelf` | 按上一轮编号映射到真实 `book_id`，绿色反馈条 + 角标 +1，书架出现「AI 助手添加」；重复添加提示已在书架 |
| `推荐适合我的书`（对比右上开关） | 隐私对比 | 开启：按你书架的高频类目推荐（如 #1262 → 许三观卖血记 / 边城）；关闭：按全馆加权分推荐（白夜行 / 小王子） |
| 没有上一轮推荐时说 `把第二本加到书架` | 兜底引导 | 不报错，提示先让它推荐几本 |

### Mock 状态持久化与重置

Mock 状态保存在浏览器 `localStorage`，**刷新页面 / 重启 dev server 不丢**（手动加的书、AI 加的书、新账号、对话历史都会保留）。

- 重置全部 Mock 数据：DevTools → Application → Local Storage 删除 `library-agent.mock-state-v2`，或控制台执行：
  ```js
  localStorage.removeItem('library-agent.mock-state-v2'); location.reload()
  ```
- 其他本地存储键：`library-agent.currentUserId`（当前演示账号）、`library-agent.useProfile`（隐私开关状态）。

---

## 六、API 对接清单（`src/api/client.js`）

| # | 接口 | client.js 函数 | 主要使用页面 |
| --- | --- | --- | --- |
| 1 | `GET /api/health` | `getHealth()` | 预留（可在联调时自检） |
| 2 | `GET /api/users` | `getUsers()` | 全局初始化 / 账号切换器 |
| 3 | `POST /api/users` | `createUser({username, persona})` | 账号切换器「新建轻量账号」 |
| 4 | `GET /api/books/categories` | `getCategories()` | 首页类目书量 |
| 5 | `GET /api/books/recommendations` | `getRecommendations({user_id, limit, exclude_ids})` | 首页推荐流 / 换一批 |
| 6 | `GET /api/books/rankings` | `getRankings({type, category, limit, user_id})` | 排行榜 |
| 7 | `GET /api/books/analytics` | `getAnalytics()` | Spark 分析看板 |
| 8 | `GET /api/books/search` | `searchBooks({q, category, min_rating, mode, user_id, limit})` | 智能搜索 |
| 9 | `GET /api/books/{book_id}` | `getBookDetail(bookId, userId)` | 详情弹层 |
| 10 | `GET /api/shelf` | `getShelf(userId)` | 书架页 / 全局书架角标 |
| 11 | `POST /api/shelf` | `addToShelf({user_id, book_id, source})` | 书卡加书架（`manual`） |
| 12 | `DELETE /api/shelf/{book_id}` | `removeFromShelf(bookId, userId)` | 书架页移出 |
| 13 | `GET /api/chat/history` | `getChatHistory(userId, sessionId)` | 导读舱历史 |
| 14 | `POST /api/chat` | `sendChat(payload)` | 导读舱发送消息 |

`sendChat` 请求体严格按契约：`{ user_id, session_id, message, use_profile, history, last_recommended_books }`；`last_recommended_books` 由页面从最近一条含 `recommended_books` 的助手消息自动提取为 `[{index, id, title}]`。发送成功后页面会再取一次 `GET /api/chat/history` 作为消息列表的唯一数据源，因此真实后端必须持久化本轮 user / assistant 两条消息（与 `docs/04-tasks/role-C-backend.md` 要求一致）。

### 切真实后端时请后端同学确认的字段

- `BookCard`：`id/title/author/publisher/publish_year/isbn/rating/rating_count/weighted_score/category/summary/cover_url/source_url/in_shelf`；推荐与搜索额外带 `match_score`、`reason`（`reason` 为空时卡片自动隐藏理由条）。
- `GET /api/books/{id}`：`{ book: {...含 edition_title/version_count/description_type/provider}, reviews: [{id, star, vote_count, review_date, comment}], similar_books: [...] }`。
- `GET /api/shelf`：`{ user_id, total, items: [{book_id, source, added_at, book}] }`，`source ∈ seed|manual|agent`。
- 错误响应：非 2xx 时读取 `{ "detail": "..." }` 并直接展示在页面错误态 / Toast 中。
- 若后端字段缺失，页面不会白屏：`reason`/`match_score` 缺省自动隐藏；`summary`/`isbn` 等为空显示占位；接口失败展示错误态与「重试」按钮。

---

## 七、自测与验收情况

已完成的自动 / 半自动验证（Role D 本地）：

- [x] `npm install` 正常；`npm run build` **零报错**（约 2.5 秒，产物 gzip 后主包约 82 KB）。
- [x] `npm run dev` 在 `5173` 启动，5 个路由均可访问。
- [x] Mock 14 个接口脚本回归：**57 项断言全部通过**（推荐策略 / 换一批不重复 / 冷启动 / 三类榜单排序 / 类目筛选 / 搜索过滤与历史写入 / 详情短评与相似书 / 404 / 书架幂等 / 对话 3 场景 / 隐私开关对比 / 历史持久化）。
- [x] 无头 Chrome 实走（1440×1100）：
  - 首页 12 张书卡 → 点击封面打开详情弹层（简介 / 3 条短评 / 6 本相似书）→ Esc 关闭；
  - 首页「加入书架」→ 角标 8 → 9 + Toast；
  - 导读舱：`最近想看点有意思的书` → 4 个可点选项 → 点「烧脑推理小说」→ 2 张 `#1 #2` 书卡 + 折叠 `tool_trace`；再说 `把第二本加到我的书架` → 绿色反馈条（`book_id=310`）+ 角标 9 → 10；
  - 书架页：`全部藏书 10 | 历史收藏 8 | 手动收藏 1 | AI 助手添加 1`，AI 添加的书显示「AI 助手添加」徽章；
  - 排行榜页：ALS 卡显示 RMSE `0.8421` / MAE `0.6513`；4 张分布图正常渲染；
  - 搜索页：点示例「反转震撼的推理小说」→ 命中 7 本，混合模式标识正确；
  - 移动端视口 390×844：首页单列、导航折叠为汉堡菜单、无横向溢出。
- [x] 全 `src/` 无 `localhost:8000` 硬编码；无 `pyspark` / 密钥写入。

**尚未验证（依赖他人产出，不是代码问题）**
- [ ] 真实封面 `/covers/1.jpg`、`/covers/981.webp` 的加载：数据集已放到 `data/recommend/`（含 `covers/` 2,222 张：2,182 jpg + 34 webp + 6 png，约 50.11MB；纯图书 `cover_path` 缺失 0），但需要后端挂载 `/covers` 静态目录后才能实测，目前 Mock 模式下仍走「精装兜底」样式。
- [ ] 关闭 Mock 后的端到端联调：等 C 的 `backend/` 与 A 的 v2 版 `library.db` 合入 `main` 后执行（见第二节步骤）。

---

## 八、常见问题（FAQ）

**Q1：为什么页面上的封面都是我生成的「精装书封」而不是真实图片？**
A：两种原因都属于预期：① Mock 模式下没有后端静态目录，`/covers/x.jpg` 取不到 → 自动降级；② 后端未启动时 `/covers` 代理无响应。数据集（含 2,222 张真实封面）现已放到 `data/recommend/`，启动后端并把 `VITE_USE_MOCK=false` 后就会显示真实封面；个别书没有封面或加载失败时仍会优雅降级为精装书封。

**Q2：切到 `VITE_USE_MOCK=false` 后页面提示「无法连接数据服务」？**
A：后端未启动或端口不是 8000。先确认 `http://localhost:8000/api/health` 可访问，再刷新。若暂时没有后端，把 `frontend/.env` 改回 `true` 并重启 dev server。

**Q3：我在首页/书架加的书，刷新后还在吗？在真实后端下呢？**
A：Mock 模式已做 localStorage 持久化，刷新仍在；重置方法见第五节。真实后端下由 SQLite `user_shelf` 持久化，与浏览器无关。

**Q4：新建的账号在首页为什么是「冷启动热门」？**
A：新账号没有 `dataset_user_id`，没有 ALS 离线预测记录，也没有书架与搜索历史，符合契约的 `cold_start_popular` 策略。给它加几本书或搜索几次后再回首页，就会切换为 `vector_category` 等策略。

**Q5：点「换一批」会不会把推荐换空？**
A：不会。页面累加 `exclude_ids`，当全部候选都排过一轮、结果为空时自动清空排除并重新推荐一轮，同时 Toast 提示。

**Q6：搜索「适合零基础的 Python 入门书」为什么能搜到 Python 书？**
A：Mock 用「类目同义提示 + token 覆盖」近似语义检索；真实后端由 A 的 `BookSearchEngine` 调 `BAAI/bge-large-zh-v1.5` 做向量点积，接口与展示完全一致。

**Q7：端口 5173 被占用？**
A：`npm run dev -- --port 5174`；注意此时后端 CORS 需包含新端口（`CORS_ORIGINS`），但走 Vite 代理时是同源请求，不受 CORS 影响。

**Q8：`npm run preview` 下接口 404？**
A：`preview` 不会启动 dev 代理，仅用于检查构建产物。联调和演示请用 `npm run dev`。

---

## 九、答辩演示建议路径（约 2 分钟）

1. **首页**（默认 `#865 编程与投资读者`）：指出画像标签、`ALS + 向量三路融合` 策略徽章与每本书的推荐理由；点一次「换一批」→ 书单整体换新。
2. 点右上角切换到 `#1436 推理悬疑迷`：推荐流立刻变成推理 / 武侠向，书架角标变为 8。
3. **排行榜**页下滚到「PySpark 离线大数据与 ALS 模型评估」：念出 RMSE 0.8421 / MAE 0.6513 / 评估 6,420 行，再指一下 26 类目分布与评分区间。
4. **AI 导读舱**：先发 `最近想看点有意思的书` → 出现 4 个可点选项（追问而非盲搜）；点「烧脑推理小说」→ 两张带 `#1 #2` 的书卡与可展开的「思考轨迹」；再说 `把第二本加到我的书架` → 绿色反馈条 + 角标 +1。
5. 切到 **我的书架** 页：展示刚加入的书带「AI 助手添加」徽章，并可筛选三种来源。
6. 回到导读舱把隐私开关关掉，再问 `推荐适合我的书` → 对比开 / 关两种推荐结果，说明 `use_profile` 生效。
7. 任一页面点书卡封面 → 详情弹层：完整简介、NeoDB 原条目「打开 / 复制链接」、高赞短评、ALS Top-6 相似书。

---

## 十、已知限制与后续可做

- 对话为普通 JSON 同步响应（按契约**不做 SSE 流式输出**）；真实 DeepSeek 响应通常需 2~6 秒，页面已提供「正在翻书、读短评…」思考态，若后端更慢可考虑在后端优化或前端加超时提示（当前 fetch 无超时限制）。
- 真实封面与端到端联调待 A / C 产出到位后进行。
- Mock 数据中的统计数字仅为演示结构，最终答辩请以真实 `data/spark_analytics.json` 为准。
- 代码改动已提交并推送到 `origin/feat/frontend`，等待组长 C 审阅后合并 PR；`data/recommend/` 数据集按 `.gitignore` 不进入 Git，仅保留在各成员本地。
