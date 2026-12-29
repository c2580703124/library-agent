# Role D 任务书（v2.1）：前端界面与答辩演示工程师

- **负责分支**：`feat/frontend`
- **允许修改目录**：`frontend/`
- **严禁修改目录**：`data_pipeline/`、`agent/`、`backend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[02-api-contract.md](../02-api-contract.md)

---

## 一、你的核心使命

使用 **Vue 3 + Vite + Tailwind CSS v3 + vue-router** 打造读者视角、清爽克制的智能图书馆平台，完整覆盖核心业务流程与数据合规要求：
- **真实本地图书封面**（来自 `/covers/...`，图片加载失败自动优雅降级为精装书封样式）；
- **3 位真实历史映射演示账号**一键切换与现场新建账号（实时刷新书架与首页推荐流）；
- **5 星制评分展示**、26 类目网格弹出筛选（`CategoryPicker.vue`）；
- **书籍详情**：展示完整简介、出版/ISBN 信息、**NeoDB 原条目链接**（打开外链 + 一键复制）、**真实读者高赞短评**（默认 2 条可展开全部）、**相似书推荐**；
- **AI 导读舱**：`use_profile` 隐私开关（“参考我的书架与搜索记录”）、loading 思考态、2×2 `ask_user` 可点击选项卡片、内嵌真实封面书卡、**“把第二本加到书架”**编号映射、`shelf_updated` 反馈条与角标实时同步；
- **全局页脚**：按 NeoDB 开发者须知注明书目数据来源于 **NeoDB API**。

> [!NOTE]
> **答辩展示与技术面板说明（方案 B 已落地）**：普通读者主导航保持清爽，同时额外提供两个低干扰的答辩演示入口：
> 1. **数据与算法视图（`/analytics`，`AnalyticsView.vue`）**：侧栏低调入口，调用 `GET /api/books/analytics` 展示 PySpark 数据规模、ALS `RMSE / MAE` 指标、26 类目分布、5 星制评分区间、高产作者与出版年代趋势；
> 2. **对话内「查看思考过程」（`ToolTrace.vue`）**：在 `ChatView.vue` 中以折叠面板展示 `tool_trace` 工具调用步骤、参数与本轮 `used_profile` 状态。

---

## 二、工程搭建与 Vite 代理

```js
// frontend/vite.config.js
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api':    { target: 'http://localhost:8000', changeOrigin: true },
      '/covers': { target: 'http://localhost:8000', changeOrigin: true },
    }
  }
})
```

### 双模式 API 层（`VITE_USE_MOCK=true/false`）
- Mock 数据严格遵循 **5 星制**、**26 类目**、真实 `BookCard` / `BookReviewItem` 字段与 3 种 `/api/chat` 典型场景；
- **默认值提示**：`src/api/client.js` 在未设置 `VITE_USE_MOCK` 时默认走 Mock（`true`）；联调真实后端时请在 `frontend/.env` 设置 `VITE_USE_MOCK=false` 并重启 `npm run dev`，组件一行不用改。

---

## 三、页面与核心组件设计

### 公共组件
1. **`AppSidebar.vue`**：左侧固定侧栏（窄屏 `<1024px` 变为顶部细条 + 左滑抽屉）——品牌（拾页 · 智能图书馆）→ 导航（`首页` | `AI 导读` | `榜单` | `智能搜索` | `我的书架 · 计数角标`）→ 底部当前用户卡片（点击向上弹出「切换账号 / 新建账号」，覆盖 `#865 编程与投资读者` / `#1436 推理悬疑迷` / `#1262 中国文学读者` 及新建昵称）。
2. **`CategoryPicker.vue`**：26 类目网格弹出面板（带色点与书量，窄屏底部弹出），用于首页与榜单/搜索页筛选。
3. **`BookCover.vue`（真实封面 + 精装兜底）**：
   - 优先渲染 `<img :src="coverUrl" :alt="title" loading="lazy" @error="imgFailed = true" />`；
   - 若无 `coverUrl` 或图片加载失败（如 Mock 模式下），优雅渲染按类目配色的精装书封样式（含纸面颗粒、书脊高光、压印细框、淡入过渡），保证视觉整洁永不裂图。
4. **`BookCard.vue`**：`BookCover` + 作者/评分/一行推荐理由 `reason` + 主操作按钮（`加入书架 / 已在书架`），整卡可点开详情。
5. **`BookDetailModal.vue`**：
   - 完整简介、出版社/出版年/ISBN，焦点锁定并在关闭后回归触发按钮；
   - **NeoDB 原条目按钮**：底部吸底操作条，若 `source_url` 非空提供外链按钮 + 一键复制链接；
   - **真实读者高赞短评区**：展示 `reviews`（星级 + 点赞数 + 日期 + 正文，默认 2 条可展开全部）；
   - **相似书推荐**：三列展示 `similar_books`（“喜欢这本书的人，也读了”）。
6. **`AppFooter.vue`**：简洁页脚，注明书目、简介与短评数据来自 [NeoDB API](https://neodb.social/developer/)，仅用于学习与演示。
7. **`ToolTrace.vue` / `CollapsibleSection.vue`**：用于 AI 导读内折叠展示 `tool_trace` 与 `used_profile`，以及数据与算法页的可折叠区块。

### 5+1 个核心视图
1. **首页发现（`/`）**：轻量欢迎区 + 收藏/偏好/近期搜索速览 + `CategoryPicker` 类目入口 + 个性化推荐流 + **“换一批”** 按钮（传 `exclude_ids`）。
2. **馆藏榜单（`/rankings`）**：Top 3 领奖台式展示 + 第 4 名起紧凑列表；下划线滑动 Tab（`综合口碑榜` / `高分榜` / `热度榜`）+ 26 类目筛选。
3. **智能搜索（`/search`）**：药丸大搜索框 + 已选条件 chips（可点击移除）+ `语义+关键词混合 / 纯关键词` 模式切换 + 26 类目 & **最低星级（0~5★）** 过滤 + 命中词高亮。
4. **我的书架（`/shelf`）**：**「网格 / 层板」双视图** + 收藏来源色点徽章（`seed` / `manual` / `agent`），支持一键移除并同步角标。
5. **AI 导读（`/chat`）**：
   - 单栏直铺式对话 + 顶部 **`参考我的书架与搜索记录`（`use_profile`）隐私开关** + `新开对话`；
   - 空态 2×2 示例卡（对话开始后折叠为快捷 chips）、Loading 思考态、2×2 **`ask_user`** 箭头卡片、内嵌真实封面书卡、**“把第二本加到书架”**编号映射、`shelf_updated` 绿色反馈条（带“去书架看看”并同步角标）及 **`ToolTrace.vue`（「查看思考过程」折叠面板，展示 `tool_trace` 与 `used_profile`）**。
6. **数据与算法（`/analytics`，答辩演示专用，`AnalyticsView.vue`）**：不在普通读者主导航中，通过侧栏低调入口访问，调用 `GET /api/books/analytics` 展示 PySpark 统计与 ALS 评估指标（`RMSE` / `MAE` / `bayesian_min_votes_m` / 各类分布图）。

---

## 四、自测与验收清单

- [ ] `npm install && npm run build` 零报错、`npm run dev` 在 `5173` 正常启动（Windows 可使用 `frontend/start-dev.bat` 与 `frontend/stop-dev.bat` 一键启停）。
- [ ] Mock 模式与真实后端（`frontend/.env` 设置 `VITE_USE_MOCK=false` 并重启 Vite）均能走通全部 5 个页面及 `/api/chat` 的 3 种典型场景。
- [ ] 实测图片 `/covers/1.jpg` 与 `/covers/981.webp` 真实加载正常，断图能平滑降级为精装书封样式。
- [ ] 切换 3 个真实演示账号及新建账号后，首页推荐流与书架内容正常更新。
- [ ] 详情页可见高赞短评（默认 2 条可展开）、相似书及可点击/复制的 `source_url`，页脚保留 NeoDB 署名。
- [ ] 对话中说“把第二本加到我的书架”后，弹出绿色反馈条、侧栏书架角标同步更新、书架页可见 `AI 助手添加` 来源徽章。
- [ ] 全工程 `src/` 内无硬编码 `http://localhost:8000`（统一走 `/api` 与 `/covers` 相对路径代理），无 `.env` 或密钥提交。
