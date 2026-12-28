# Role D 任务书（v2.0）：前端界面与答辩演示工程师

- **负责分支**：`feat/frontend`
- **允许修改目录**：`frontend/`
- **严禁修改目录**：`data_pipeline/`、`agent/`、`backend/` 及公共契约区
- **必读前置契约**：[AGENTS.md](../../AGENTS.md)、[02-api-contract.md](../02-api-contract.md)

---

## 一、你的核心使命

使用 **Vue 3 + Vite + Tailwind CSS v3 + vue-router** 打造清爽现代的智能图书馆平台，完整呈现所有答辩亮点：
- **真实本地图书封面**（来自 `/covers/...`，图片加载失败自动优雅降级为精装书封样式）；
- **3 位真实历史映射演示账号**一键切换（即时体验不同人设的 PySpark ALS + 向量融合推荐差异）；
- **5 星制评分展示**、头部 8 大热门类目快捷筛选 + 下拉查看全部 26 类目；
- **书籍详情**：展示完整简介、出版/ISBN 信息、**NeoDB 原条目链接**（合规要求）、**真实读者高赞短评**、**PySpark ALS 相似书推荐**；
- **PySpark 馆藏分析与 ALS 模型评估看板**（展示 RMSE / MAE 真实指标与清洗/分布可视化）；
- **AI 导读舱**：隐私开关 `use_profile`、loading 思考态、`ask_user` 可点击选项卡片、带 `#1 #2 #3` 编号的内嵌书籍推荐卡片、书架变更绿色横幅 + 角标实时同步、可折叠 `tool_trace`；
- **全局页脚**：按 NeoDB 开发者须知注明书目数据来源于 **NeoDB API**。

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
- 联调时设 `VITE_USE_MOCK=false`（或去掉该变量），组件一行不用改。

---

## 三、页面与核心组件设计

### 公共组件
1. **`AppHeader.vue`**：品牌 Logo + 导航（`首页发现` | `榜单与 Spark 分析` | `智能搜索` | `我的书架 (计数角标)` | `AI 导读舱`）+ 右侧轻量用户切换器（切换 `#865 编程与投资读者` / `#1436 推理悬疑迷` / `#1262 中国文学读者` + 新建昵称）。
2. **`BookCover.vue`（真实封面 + 精装兜底）**：
   - 优先渲染 `<img :src="coverUrl" :alt="title" loading="lazy" @error="imgFailed = true" />`；
   - 若无 `coverUrl` 或图片加载失败（如 Mock 模式下），优雅渲染按类目配色的精装书封样式（含书脊折痕、书名、作者、星级），保证视觉整洁永不裂图。
3. **`BookCard.vue`**：`BookCover` + 类目徽章 + **5 星制评分与评分数** + 两行简介 + 推荐理由 `reason`（若有）+ `加入书架 / 已在书架` 按钮 + 可选 `badgeIndex`（`#1 #2 #3`）。
4. **`BookDetailModal.vue`（或 `/books/:id`）**：
   - 完整简介（标注 `description_type`）、作者/出版社/出版年/ISBN/归并版本数；
   - **NeoDB 原条目按钮**：若 `source_url` 非空，提供“打开来源页面”外链按钮 + “复制链接”按钮；
   - **真实读者高赞短评区**：展示 `reviews`（星级 + 点赞数 + 日期 + 评论正文）；
   - **PySpark ALS 相似书推荐**：展示 `similar_books`（Top-6）。
5. **`AppFooter.vue`**：简洁页脚，注明“本项目书目与封面元数据使用 [NeoDB API](https://neodb.social/developer/)，仅用于课程实训与原型演示”。

### 5 个核心视图
1. **首页发现（`/`）**：展示当前用户画像标签（`top_categories`）、推荐策略徽章（`ALS+向量三路融合` / `向量+类目` / `冷启动热门`）、**“换一批”** 按钮（传 `exclude_ids`）、头部 8 热门类目胶囊 + “全部 26 类”下拉。
2. **排行榜与 PySpark 分析（`/rankings`）**：
   - 榜单 Tab：`贝叶斯加权榜` / `高分榜` / `热度榜` + 26 类目筛选；
   - **PySpark 离线大数据与 ALS 评估看板**（调 `GET /api/books/analytics`）：
     - 指标卡：`2,025` 纯图书、`122,540` 真实评分、`5,000` 位用户、`6,661` 条短评；
     - **ALS 模型评估高亮卡**：`RMSE`、`MAE`、`rank`、`max_iter`、`evaluated_test_rows`（答辩核心亮点！）；
     - Tailwind 简洁横向条形图：Top 类目分布、5 星制评分区间分布、高产作者 Top 10、出版年代趋势。
3. **智能搜索（`/search`）**：自然语言搜索框（示例提示如 `"适合零基础的 Python 入门书"` / `"反转震撼的推理小说"`）+ `语义+关键词混合 / 纯关键词` 模式切换 + 26 类目 & **最低星级（0~5★）** 过滤。
4. **我的书架（`/shelf`）**：展示收藏来源徽章——`历史收藏 (seed)` / `手动收藏 (manual)` / `AI 助手添加 (agent)`，支持一键移除并同步角标。
5. **AI 导读舱（`/chat`）**：
   - 顶部：**`是否参考个人书架与搜索历史` 隐私开关 Toggle** + `新开对话`；
   - 对话流：Loading 思考态、`ask_user` 可点击选项卡片、带 **`#1 #2 #3` 编号角标**的内嵌真实封面书卡 + 一键加书架、**`shelf_updated` 绿色反馈条**（自动刷新书架角标）、可折叠 **`tool_trace`** 思考轨迹胶囊；
   - 底部快捷提问芯片：`"最近想看点有意思的书"`、`"推荐两本高口碑推理小说"`、`"把第二本加到我的书架"`。

---

## 四、自测与验收清单

- [ ] `npm install && npm run build` 零报错、`npm run dev` 在 `5173` 正常启动。
- [ ] Mock 与真实后端（关 Mock）均能走通全部 5 个页面及 `/api/chat` 的 3 种典型场景。
- [ ] 实测图片 `/covers/1.jpg` 与 `/covers/981.webp` 真实加载正常，断图能平滑降级为精装书封样式。
- [ ] 切换 3 个真实演示账号后，首页 ALS+向量推荐流与书架内容明显变化。
- [ ] 排行榜页完整展示 PySpark ALS 的 RMSE / MAE 与 5 星制分布；详情页可见高赞短评与可点击/复制的 `source_url`。
- [ ] 对话中说“把第二本加到我的书架”后，弹出绿色反馈条、右上角书架角标 +1、书架页可见 `AI 助手添加` 徽章。
- [ ] 全工程无硬编码 `http://localhost:8000`（统一走 `/api` 与 `/covers` 相对路径代理）。
