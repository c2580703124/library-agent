# 拾页 · 智能图书馆前端（Role D 使用文档）

> AI Agent 智能图书馆推荐平台的前端界面与答辩演示层。技术栈：**Vue 3.4 + Vite 5 + Tailwind CSS v3 + vue-router 4 + lucide-vue-next**。  
> 本目录由 **Role D（前端界面与答辩演示）** 独占维护，仅修改 `frontend/`，不改动 `data_pipeline/`、`agent/`、`backend/` 与公共契约区。

---

## 当前界面形态（读者视角 · 左侧栏版）

- **布局**：左侧固定侧栏 —— 品牌（拾页 · 智能图书馆）→ 导航（首页 / AI 导读 / 榜单 / 智能搜索 / 我的书架·角标）→ 底部小分组「答辩演示」（数据与算法）→ 当前用户卡片（点击向上弹出「切换账号 / 新建账号」）；主区是内容画布；窄屏（<1024px）变为顶部细条 + 左滑抽屉。
- **首页**仍是开场页（问候 + 收藏/偏好速览 + 类目入口 + 推荐流 + 换一批）；**「开启新对话」按钮放在 AI 导读页内**，不占侧栏。
- **面向读者收敛（默认）**：普通页面不出现 Spark / ALS / 贝叶斯 / RMSE / MAE / `use_profile` / `tool_trace` / `book_id` / 匹配度 / 加权分 / 内部编号 / Mock 徽标 / 数据集编号等技术信息。
  - 榜单页只保留读者榜单（综合口碑榜 / 高分榜 / 热度榜 + 类目筛选），不展示评估看板；
  - 详情改为右侧「抽书」抽屉，只保留内容简介、出版信息（出版社 / 出版年 / ISBN）、读者短评与「喜欢这本书的人，也读了」；
  - AI 导读为单栏问答：默认不显示思考轨迹与编号映射；加书架提示为「已将《…》加入你的书架 + 去书架看看」；
  - 首页推荐理由为口语化文案（如「你常读「推理」类的书，这本口碑也很稳」）。
- **答辩演示入口（方案 B，低干扰）**：老师希望看到 Spark / PySpark 与 Agent 工具调用过程，因此增加了两个默认不打扰读者的入口——
  - **`/analytics`「数据与算法」**：侧栏导航下方单独分组「答辩演示」里的入口（带「演示」小标签），普通主导航仍只有 5 项。页面展示数据规模 KPI、PySpark + MLlib ALS 评估（RMSE / MAE / 评估行数 / rank / maxIter / regParam / coldStart）、类目分布、评分区间分布、高产作者 Top 10、出版年代趋势、推荐与检索融合公式、Agent 4 个工具清单与 `tool_trace` 说明；除 KPI 与 ALS 高亮卡外，分项均为可折叠面板（`CollapsibleSection`）。
  - **AI 导读「查看思考过程」**：在隐私开关右侧的一个小开关，**默认关闭**；打开后每条助手回答下方出现可折叠的「查看思考过程 · N 步工具调用」，逐条展示工具名、摘要、参数 JSON 与本轮 `used_profile`；最后一条回答默认展开。关闭开关立即恢复读者视角（页面不出现 `tool_trace` 等字样）；开关状态保存在 localStorage。
- 接口与 Mock 数据**未删减**：`analytics`、`tool_trace`、`strategy` 等字段仍在 API 返回里；`/analytics` 直接调用 `getAnalytics()`，AI 导读直接读取 `metadata.tool_trace`。
- **新建账号（现场创建读者）**：侧栏左下角用户卡片 → 「切换账号」弹层底部的「新建账号」（昵称必填 + 一句话喜好可选）→ 创建并切换；移动端在抽屉底部。新账号没有历史记录，首页从「馆藏里口碑最好的书」开始（`cold_start_popular`），**收藏几本或搜索几次后**自动转为个性化推荐（`vector_category`：书架/搜索向量 + 类目偏好），推荐理由也随之变成「你常读「X」类的书」。清空登录态不会删除已创建账号（Mock 模式下存入 localStorage）。
- **可视化优化（P0 + P1 已实施，2026-12-29）**：按 [`docs/visual-optimization-plan.md`](docs/visual-optimization-plan.md) 落地——
  - 设计令牌：7 档字阶、AA 对比度的 `ink-faint`、`paper-card` 与纸底明度差、`success / warning / info / danger` 语义色（去掉 emerald/violet/teal 杂色）、统一圆角/阴影/动效时长与 `prefers-reduced-motion`；
  - `BookCover` 精装兜底升级（纸面颗粒、书脊高光、压印细框、加载前类目色占位 + 淡入）；`BookCard` 信息降噪（封面 88px、作者/评分/一行理由、只留「加入书架」一个主按钮、整卡可点开详情）；
  - 首页改为轻量欢迎区（左侧色条 + 大号衬线问候 + 统计胶囊 + 偏好/近期搜索一行）；类目入口改用 `CategoryPicker` 弹出面板（2–3 列网格带色点与数量，移动端底部弹出）；
  - 详情弹层：纸白头部 + 封面背后色晕、评分一行、短评默认 2 条可展开、相似书三列迷你卡、底部吸底操作条；焦点锁在弹层内并在关闭后回到触发按钮；
  - AI 导读改「直铺式」：助手回答不再包气泡、用户消息浅色药丸、28px 助手头像、`ask_user` 2×2 箭头卡片、药丸输入框 + 圆形发送按钮、空态大号衬线欢迎语 + 2×2 示例卡（带说明），对话开始后快捷提问折叠为一行 chips；
  - 榜单 Top 3 领奖台式展示（大号 1/2/3 + 封面 120）+ 第 4 名起紧凑行 + 下划线滑动 Tab；搜索页药丸大搜索框 + 可点掉的已选条件 chips + 命中词高亮；书架页新增「网格 / 层板」双视图（层板为纯 CSS 书架层板）与来源色点徽章；
  - 侧栏激活态 3px 指示条 + `aria-current`，移动抽屉左滑入 220ms 并锁定背景滚动，书架角标变化弹一下，换一批淡出 + 新卡片交错淡入，骨架屏改 shimmer，全局 `:focus-visible`、跳到主要内容链接、纯图标按钮补齐 `aria-label`。
- **P2 视觉增强（已实施，2026-12-30，本地预览，未提交/未推送）**——
  - **真实封面取色**：`utils/coverColor.js` 用 canvas 量化取主色并缓存；`BookCover` 加载成功后向上抛 `cover-color`，`BookCard` / `TodayPick` 的 hover 光晕与 `BookDetailModal` 头部色晕跟随封面主色，取色失败或 Mock 兜底自动回落到类目色；
  - **深色模式**：Tailwind 色板全部改为 CSS 变量（`style.css` 的 `:root` / `:root.dark`），纸底转 `#0F1513`、卡片 `#1E2421`、文字 `#EDE8DC`；`utils/theme.js` 支持 `prefers-color-scheme` 跟随与手动切换（侧栏 / 移动端顶栏按钮，localStorage 记忆），`index.html` 首帧前应用避免闪白；
  - **共享元素动效**：点击书卡封面 → 详情头部封面 320ms FLIP 放大；加书架时封面克隆体 250ms 飞向侧栏「我的书架」（`utils/flyToShelf.js`，`prefers-reduced-motion` 自动关闭）；
  - **今日书单**：推荐流前新增 `TodayPick.vue` 大卡——优先取书架最近加入的一本（最近在读），没有书架时取今日第一本推荐，附一句编辑荐语，网格自动去重；
  - **品牌符号**：`BrandMark.vue` 自定义「翻页书本 + 琥珀书签」Logo，用于侧栏 / 抽屉 / 空状态插画，并生成 `public/favicon.svg` 站点图标；
  - **文案统一**：按钮统一动宾短语（加入书架 / 换一批 / 去 AI 导读 / 打开原条目 / 查看详情与短评……）；`format.js` 新增 `friendlyError(err, action, suggestion)`，错误提示统一为「原因 + 下一步」；数据看板色板统一为 brand 单色系 + amber 强调、数值右对齐。
- **P3 读者个性化（已实施，2026-12-30，本地预览，未提交/未推送；本阶段起按 PC 端设计，不再做移动端专门适配）**——
  - **你的阅读构成（书架页）**：暖色纸感三卡布局，可收起并记住状态——类目环图（SVG 环 + 悬停/聚焦联动中心数字与图例）、主题词云（来自二三级标签，点击可直接搜该主题）、年代分布（无坐标轴软条）。仅展示读者能看懂的自我认知，不出现技术指标。
  - **搜索个性化**：搜索框聚焦时弹出「最近搜过 / 常逛主题（来自书架标签）/ 常读类目」面板；点击主题直接检索（Mock 检索已支持二三级标签命中）；无结果时不再只给空状态，而是给出「相近主题 / 常逛主题」chips、清空条件与「让 AI 导读帮我找」。
  - **书脊视图 + 右侧抽书抽屉**：书架页可在「网格 / 书脊」间切换；书脊按类目配色、高低错落立在木层板上，点击时先「抽出」再从右侧滑入 580px 详情抽屉（书脊色边条、轻 3D 侧立封面、吸底操作条、Esc/遮罩关闭、焦点锁与关闭后还原）；详情不再使用居中弹层。
  - **可选翻页音效**：侧栏底部新增「翻页音效」开关，**默认关闭**；打开后用 Web Audio 合成纸页翻动声（无音频资源文件），在打开抽屉、切换相似书时播放。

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

| 命令                | 作用                                                             |
| ----------------- | -------------------------------------------------------------- |
| `npm run dev`     | 启动开发服务器（端口 5173，代理 `/api`、`/covers` 到 `http://localhost:8000`） |
| `npm run build`   | 生产构建，产物输出到 `frontend/dist/`（已 gitignore）                       |
| `npm run preview` | 预览构建产物（注意：preview 不带 dev 代理，联调请用 `npm run dev`）                |

### 一键启动 / 关闭脚本（Windows）

不想开终端敲命令时，双击脚本即可（脚本在 `frontend/` 下；工作区根目录 `E:\WorkBuddydata\2026-12-28-09-33-12\` 还有同名转发副本）：

| 脚本              | 作用                                                                                                                                                   |
| --------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `start-dev.bat` | 一键启动：缺 `node_modules` 时自动 `npm install` → 隐藏窗口后台启动 Vite（日志写 `dev-server.log`）→ 轮询等待 `http://localhost:5173/` 就绪 → 自动打开浏览器。若 5173 已在运行则直接打开浏览器并提示 PID |
| `stop-dev.bat`  | 一键关闭：找到监听 5173 的进程并结束其进程树 → 校验端口已释放，打印 `[OK] … Port 5173 is free.`                                                                                   |

脚本依赖 Windows 10+ 自带的 PowerShell（`Get-NetTCPConnection`）与 Node.js；`dev-server.log` 已在 `frontend/.gitignore` 中忽略。改端口时改脚本里的 `PORT` 变量即可（同时要改 `vite.config.js`）。

---

## 二、Mock 与真实后端一键切换

切换逻辑在 `src/api/client.js` 顶部：

```js
const RAW_FLAG = import.meta.env.VITE_USE_MOCK
export const USE_MOCK = RAW_FLAG === undefined ? true : RAW_FLAG === 'true'
```

| `frontend/.env` 配置         | 行为                                                          | 界面提示                                        |
| -------------------------- | ----------------------------------------------------------- | ------------------------------------------- |
| `VITE_USE_MOCK=true`（或未配置） | 全部 14 个接口走浏览器内 Mock（`src/api/mock/`）                        | 不显示模式徽标（面向读者；可在 DevTools → Network 看有无请求判断） |
| `VITE_USE_MOCK=false`      | 走相对路径 `/api/...`，由 Vite 代理到 FastAPI `http://localhost:8000` | 同上                                          |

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
├── public/
│   └── favicon.svg           # 拾页品牌符号 favicon（绿底白页 + 琥珀书签）
├── scripts/
│   └── gen-book-topics.mjs   # 由 data/book_topics.csv 生成 src/data/bookTopics.json（二级主题 + 三级细标签快照）
└── src/
    ├── main.js               # 挂载 App + router + 全局样式
    ├── App.vue               # 布局外壳：AppSidebar + RouterView + Footer + 全局弹层 + Toast
    ├── style.css             # 设计令牌（:root / :root.dark CSS 变量）+ 组件类 + 深色覆盖
    ├── router/index.js       # 5 个路由与页面标题
    ├── api/
    │   ├── client.js         # 14 个接口的唯一出口，按 VITE_USE_MOCK 分流
    │   └── mock/
    │       ├── catalog.js    # Mock 数据：57 本书、3 个演示用户、26 类目、短评、统计 JSON
    │       └── handlers.js   # 14 个接口的本地实现（推荐/搜索/榜单/书架/对话 3 场景）
    ├── store/app.js          # 全局状态：用户列表与切换、书架 ids 与角标、推荐刷新版本、Toast、详情弹层
    ├── utils/
    │   ├── category.js       # 25 个图书主类目（契约 26 类剔除非图书专属的「影视音乐」）、8 热门类目、26 套封面配色、策略与来源徽章文案
    │   ├── format.js         # 星级/数字/封面路径/命中高亮/友好错误文案（friendlyError）
    │   ├── theme.js          # 深色模式：跟随 prefers-color-scheme + 手动切换（<html>.dark）
    │   ├── coverColor.js     # 真实封面 canvas 取主色（缓存 + 失败回落类目色）
    │   ├── flyToShelf.js     # 加书架「飞书」克隆动效（250ms，支持 reduced-motion 关闭）
    │   ├── topics.js         # 二三级标签快照懒加载、按 id/书名匹配、全库主题索引（词云/搜索建议共用）
    │   └── sound.js          # 翻页音效：Web Audio 合成（默认关，localStorage 记忆，无音频素材）
    ├── components/
    │   ├── AppSidebar.vue        # 左侧栏：品牌 + 5 导航（激活指示条 + 书架角标弹跳）+ 底部用户卡片（账号弹层/新建）+ 移动端顶栏与滑入抽屉
    │   ├── AppFooter.vue         # 简洁页脚：NeoDB 数据来源声明与版权
    │   ├── BrandMark.vue         # 拾页品牌符号：翻起一角的书页 + 琥珀书签（侧栏 / 空状态 / favicon）
    │   ├── TodayPick.vue         # 首页「今日书单」大卡：最近在读或今日推荐 + 编辑荐语
    │   ├── ReadingComposition.vue # 书架「你的阅读构成」：类目环图 + 主题词云 + 年代分布（暖色纸感，可收起）
    │   ├── StarRating.vue        # 5 星制只读星级（支持小数部分填充）
    │   ├── BookCover.vue         # 真实封面 <img> 优先（类目色占位 + 淡入）；缺图/失败降级为按类目配色的精装书封（纸纹/书脊/压印细框）
    │   ├── BookCard.vue          # 书卡：封面 88px、书名/作者/评分、一行推荐理由、加入书架（单主按钮）、#N 角标、命中高亮、封面主色光晕与 FLIP 起点
    │   ├── BookDetailModal.vue   # 右侧抽书抽屉：书脊色边条、轻 3D 书封、色晕头部、简介、短评（2 条 + 展开）、相似书两列、吸底操作条、focus trap
    │   ├── CategoryPicker.vue    # 类目弹出面板（2–3 列网格 + 色点 + 数量，Esc/点外关闭，移动端底部弹出）
    │   ├── CollapsibleSection.vue # 可折叠面板（标题 + 计数徽章 + 说明 + 网格行高过渡），用于「数据与算法」页
    │   ├── ToolTrace.vue         # AI 思考过程折叠块：逐条展示 tool_trace 的工具名、摘要、参数 JSON 与 used_profile
    │   ├── EmptyState.vue        # 空状态（拾页品牌插画 + 场景图标角标）
    │   ├── SkeletonCard.vue      # 加载骨架（shimmer）
    │   └── ToastHost.vue         # 全局轻提示
    └── views/
        ├── HomeView.vue      # 首页（开场页）：轻量欢迎区 + 速览胶囊、8 热门类目 + 全部类目面板、推荐流（交错淡入）、换一批
        ├── RankingsView.vue  # 榜单：下划线 Tab（综合口碑榜 / 高分榜 / 热度榜）+ 类目面板 + Top3 领奖台 + 紧凑行
        ├── SearchView.vue    # 智能搜索：药丸大搜索框 + 聚焦个性化面板、智能匹配/仅按关键词、类目面板与最低星级、已选条件 chips、命中高亮、无结果相近主题引导
        ├── ShelfView.vue     # 我的书架：阅读构成、来源筛选、网格 / 书脊双视图（书脊点击抽出）、弱化移出图标按钮
        ├── ChatView.vue      # AI 导读：直铺式对话、开启新对话、参考开关、查看思考过程开关、ask_user 2×2 卡片、#1 #2 书卡、加书架提示、药丸输入框
        └── AnalyticsView.vue # 数据与算法（答辩演示，/analytics）：KPI、ALS 评估、可折叠分布图、融合公式、Agent 工具清单
```

---

## 四、5 个页面能做什么（答辩演示对应点）

| 路由          | 页面      | 关键能力                                                                                                                                                                                                                |
| ----------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `/`         | 首页（开场页） | 轻量欢迎区（衬线问候 + 一句话画像 + 藏书/偏好/搜索统计胶囊 + 偏好与近期搜索一行）；**换一批**（累计排除已展示的 id，排完一轮自动重置）；8 热门类目胶囊 + 「全部类目」弹出面板（色点 + 书量，跳转搜索页并带入类目）；12 本书卡含口语化推荐理由；底部「热门榜单」「AI 导读」两个入口                                                           |
| `/rankings` | 榜单      | 下划线滑动 Tab（综合口碑榜 / 高分榜 / 热度榜）+ 类目面板；**Top 3 领奖台**（大号 1/2/3 + 大封面）+ 第 4 名起紧凑横向行；只展示读者视角榜单内容（**不展示 Spark 评估看板**）                                                                                                       |
| `/search`   | 智能搜索    | 药丸大搜索框（56px 主视觉）；**聚焦时展示「最近搜过 / 常逛主题 / 常读类目」个性化面板**；`智能匹配` / `仅按关键词` 切换；类目面板与最低星级（3.0~4.5）过滤；已选条件 chips；标题 / 作者 / 类目命中词高亮；**无结果时给出相近主题 / 常逛主题 chips、清空条件与「让 AI 导读帮我找」**；带 `user_id` 搜索会写入搜索历史 |
| `/shelf`    | 我的书架    | 顶部**「你的阅读构成」**（类目环图 / 主题词云 / 年代分布，可收起）；三种来历（历史收藏 / 手动收藏 / AI 助手添加）色点徽章与计数筛选；**网格 / 书脊**双视图切换（书脊按类目配色、高低错落立在木层板上，点击先「抽出」再从右侧滑入详情抽屉，偏好记在 localStorage）；移出弱化为图标按钮，移除后角标与首页推荐实时刷新 |
| `/chat`     | AI 导读   | 直铺式对话（助手回答不包气泡、用户消息浅色药丸）；页内「开启新对话」；「参考我的书架与搜索记录」开关（持久化到 localStorage）与「查看思考过程」开关（默认关，打开后可在每条回答下方折叠查看 `tool_trace`，最后一条默认展开）；空态大号衬线欢迎语 + 2×2 示例卡（带一句说明）；需求模糊时的 `ask_user` 2×2 箭头卡片；带 `#1 #2` 角标的内嵌书卡；加书架成功提示 + 「去书架看看」链接 + 侧栏书架角标实时 +1；药丸输入框 + 圆形发送按钮，对话开始后快捷提问折叠为一行 chips |
| `/analytics` | 数据与算法（答辩演示） | 侧栏底部「答辩演示」分组进入，普通主导航不显示；数据规模 5 个 KPI；PySpark + MLlib ALS 评估卡（RMSE 0.8421 / MAE 0.6513 / 评估行数 / 参数）；可折叠面板：类目分布（26 类）、评分区间分布、高产作者 Top 10、出版年代趋势、推荐与检索融合公式、Agent 4 工具清单；数据来自 `GET /api/books/analytics` |

公共组件要点：

- **`BookCover.vue`**：`<img :src="coverUrl" decoding="async" :loading="eager ? 'eager' : 'lazy'" :fetchpriority="eager ? 'high' : undefined">` 优先，图片加载前用类目主色占位、加载完淡入 200ms；当 `cover_url` 为空或加载失败（404 / 无后端 / Mock 模式）时，自动渲染精装书封：按 26 个类目取渐变底色 + 纸面颗粒 + 书脊高光 + 压印细框 + 衬线书名 + 作者 + 星级 + 「拾页」书标，**永不裂图**。列表前 4 张书卡传入 `eager` 提前加载。
- **`BookCard.vue`**：封面 88px（hover 微放大）、书名（衬线，最多 2 行）、作者 · 类目一行、★ 评分与人数、单行推荐理由（图标 + 文字，不再铺浅绿色块）、底部只留「加入书架」一个主按钮（已收藏为描边 pill「已在书架」，刚加入的 1.4 秒内显示「已加入」）。整张卡可点击打开详情；支持 `#1 #2 #3` 编号角标、`highlight` 命中词高亮与 `eager` 首屏加载。
- **`BookDetailModal.vue`**：全局单例的**右侧「抽书」抽屉**（`store.openBook(id)` 打开，任意页面可用；桌面端 580px，宽 100% 上限 580px）；左侧书脊色边条 + 顶部「拾页藏书 · 从书架抽出一本」栏；封面在色晕上微侧立（hover 回正）；**主类目标签后直接以空格跟出该书的二级标准主题 + 三级细标签**（来自 `book_topics.csv` 快照，按需懒加载 `src/data/bookTopics.json`，Mock 模式按书名兜底匹配）；评分一行（★ 4.4 · 112 人评）；正文为「内容简介 → 读者短评（默认 2 条 + 展开全部 N 条）→ 喜欢这本书的人，也读了（两列迷你卡）」；底部固定操作条（加入书架 / 打开原条目 / 复制链接图标按钮）；支持 Esc / 点击遮罩关闭、`aria-modal`、Tab 焦点循环、关闭后焦点回到触发按钮、`body` 滚动锁定、切换相似书回到顶部并触发翻页音效。`work_id`、加权分、归并版本数、简介类型、数据来源等内部字段不在界面展示。
- **`ReadingComposition.vue`**：书架页「你的阅读构成」——`items` 来自书架全部藏书；三个暖色纸感卡片各自独立：① 类目环图（SVG dasharray 分段，最多显示前 6 类 + 其他；悬停/聚焦扇区或图例时中心显示占比、本数）；② 主题词云（二三级标签按词频取前 18，字号随名次/频次递减，点击跳搜索页查该主题）；③ 年代分布（1990 年前 / 90s / 00s / 10s / 20s 至今，软条无坐标轴，附「最集中的年代」与未标年份本数）。整个区块可收起并记住。
- **`CategoryPicker.vue`**：类目弹出面板（桌面端贴右上方弹出、移动端底部弹出），2–3 列网格展示「色点 + 类目名 + 书量」，支持键盘 Tab / Esc 与点击外部关闭，打开时锁定背景滚动；首页 / 搜索 / 榜单三处共用。
- **`CollapsibleSection.vue`**：可折叠面板（标题 + 计数徽章 + 说明 + 右侧旋转箭头），用 `grid-template-rows` 做 300ms 展开过渡，收起时 `inert` 防止键盘进入隐藏内容；用于「数据与算法」页的 6 个分项统计。
- **`ToolTrace.vue`**：AI 思考过程折叠块（`tool_trace`）：每条调用显示序号、工具名代码标签、摘要与参数 JSON（`<pre>` 自动换行），底部注明本轮 `used_profile`；`defaultOpen` 控制默认展开（ChatView 只在最后一条助手回答上传 `true`）。
- **`StarRating.vue`**：任何 0~5 分的小数都能正确渲染部分填充。

---

## 五、Mock 数据说明（`src/api/mock/`）

Mock 数据 100% 遵循 `docs/02-api-contract.md` 的字段与口径：**5 星制**、**26 个官方类目**、`cover_url` 一律为 `/covers/<文件名>`、`source_url` 保留 NeoDB 原条目形态。

- **57 本图书**：覆盖全部 26 个类目，`id` 使用真实 `work_id` 形态（允许跳号）；其中 `1`《"笨办法"学Python》、`42`《Python编程：从入门到实践》、`310`《嫌疑人X的献身》、`318`《白夜行》、`425`《活着》与 `docs/02` 示例及 B 的 Agent Mock 完全一致。
- **3 个演示用户**（同 `shared/constants.py`）：`1 #865 编程与投资读者`、`2 #1436 推理悬疑迷`、`3 #1262 中国文学读者`，各有 8 本 `seed` 初始书架与 2 条初始搜索词；可新建任意昵称的轻量账号（`dataset_user_id = null`，首页自动走冷启动策略）。
- **短评**：12 本书有手写的「高赞短评」；其余按评分档位生成通用短评，保证详情页与 Agent 引用永远有内容。
- **统计 JSON**：`analytics` 接口及其 Mock 数据（`als_metrics` RMSE 0.8421 / MAE 0.6513、26 类目分布等）仍完整保留在 `client.js` / `handlers.js` 中，**当前读者版界面不展示**，供后续答辩数据页或联调使用。

### 对话三种场景的触发方式（Mock）

| 你说的话                                 | 触发场景                | 表现                                                                                      |
| ------------------------------------ | ------------------- | --------------------------------------------------------------------------------------- |
| `最近想看点有意思的书` / `随便推荐` / `不知道看什么`     | 场景 A：`ask_user`     | 返回 4 个可点击方向选项，本轮不推荐书                                                                    |
| 点击任一选项，或 `推荐两本高口碑推理小说`、`推荐适合我的书`     | 场景 B：检索并推荐          | `search_books` + `get_book_detail`，返回 1~2 本带 `#1 #2` 编号、`reason` 引用短评的书卡；会**优先避开已收藏**的书 |
| `把第二本加到我的书架` / `把第一本加到书架` / `收藏《书名》` | 场景 C：`add_to_shelf` | 按上一轮编号映射到真实 `book_id`，绿色反馈条 + 角标 +1，书架出现「AI 助手添加」；重复添加提示已在书架                            |
| `推荐适合我的书`（对比右上开关）                    | 隐私对比                | 开启：按你书架的高频类目推荐（如 #1262 → 许三观卖血记 / 边城）；关闭：按全馆加权分推荐（白夜行 / 小王子）                            |
| 没有上一轮推荐时说 `把第二本加到书架`                 | 兜底引导                | 不报错，提示先让它推荐几本                                                                           |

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
|  |  |  |
| --- | --- | --- |
- `GET /api/shelf`：`{ user_id, total, items: [{book_id, source, added_at, book}] }`，`source ∈ seed|manual|agent`。
- 错误响应：非 2xx 时读取 `{ "detail": "..." }` 并直接展示在页面错误态 / Toast 中。
- 若后端字段缺失，页面不会白屏：`reason`/`match_score` 缺省自动隐藏；`summary`/`isbn` 等为空显示占位；接口失败展示错误态与「重试」按钮。

---

## 七、自测与验收情况

已完成的自动 / 半自动验证（Role D 本地）：

- [x] `npm install` 正常；`npm run build` **零报错**（约 7 秒，主包 gzip 约 82 KB）。
- [x] `npm run dev` 在 `5173` 启动，5 个路由均可访问。
- [x] Mock 14 个接口脚本回归：**57 项断言全部通过**（推荐策略 / 换一批不重复 / 冷启动 / 三类榜单排序 / 类目筛选 / 搜索过滤与历史写入 / 详情短评与相似书 / 404 / 书架幂等 / 对话 3 场景 / 隐私开关对比 / 历史持久化）。
- [x] 无头 Chrome 实走（1440×1100，读者视角左侧栏版）：
  - 侧栏导航 5 项（首页 / AI 导读 / 榜单 / 智能搜索 / 我的书架）+ 底部账号卡片；账号弹层可切换 3 位读者并新建，切换后首页问候与推荐理由随之变化，界面不出现 `#865` 等内部编号；
  - 首页 12 张书卡，推荐理由为口语化文案；正文自动扫描无 Spark / PySpark / ALS / 贝叶斯 / RMSE / MAE / `use_profile` / `tool_trace` / Mock / 匹配度 / 加权 等字样；
  - 详情弹层：内容简介 / 读者短评 / 喜欢这本书的人，也读了；无 work_id、加权分、归并版本等字段；
  - 首页「加入书架」→ 侧栏「我的书架」角标 8 → 9；
  - AI 导读：页内「开启新对话」按钮；`最近想看点有意思的书` → 4 个可点选项 → 点「烧脑推理小说」→ 2 张 `#1 #2` 书卡 →「把第二本加到我的书架」→ 绿色提示「已将《嫌疑人X的献身》加入你的书架」+「去书架看看」+ 角标 9 → 10；
|  |  |  |  |
| --- | --- | --- | --- |
  - 榜单页：综合口碑榜 / 高分榜 / 热度榜切换正常，18 本书，无评估看板；搜索页：点示例「反转震撼的推理小说」→ 命中 7 本、标识「智能匹配」；书架页：`全部藏书 10 | 历史收藏 8 | 手动收藏 1 | AI 助手添加 1`；
  - 移动端视口 390×844：桌面侧栏隐藏、顶栏汉堡按钮打开抽屉导航（5 项导航 + 账号列表 + 新建账号）。
- [x] 全 `src/` 无 `localhost:8000` 硬编码；无 `pyspark` / 密钥写入。
- [x] **P0 / P1 视觉优化回归**（2026-12-29，无头 Chrome 1440×1000 与 390×844）：
  - 首页欢迎区高度约 239px（原深绿大横幅约 400px），首屏可见第一排 3 张完整书卡 + 第二排封面；「全部类目」弹出面板共 26 项（全部 + 25 个图书主类目，已剔除 0 本的「影视音乐」），Esc 可关；换一批后卡片整体更换并淡入；
  - 详情弹层：短评默认 2 条 → 「展开全部 3 条短评」→ 3 条；相似书 6 本；焦点自动进入弹层、Shift+Tab 不逃出、Esc 关闭后焦点回到原书卡按钮；
  - AI 导读空态 4 张 2×2 示例卡（衬线大标题 30px）；发「最近想看点有意思的书」→ 4 个方向卡片 → 点「烧脑推理小说」→ `#1 #2` 书卡（白夜行 / 嫌疑人X的献身）→「把第二本加到我的书架」→ 成功色反馈条 +「去书架看看」+ 侧栏书架角标 8 → 9；助手回答不再包气泡；
  - 榜单：Top 3 领奖台 + 15 条紧凑横向行；切到「高分榜」前三变为《活着》《红楼梦》《小王子》；
  - 搜索：输入框高 56px；搜「反转震撼的推理小说」命中 7 本，命中词「推理」高亮；类目面板选「推理」后出现可点掉 chip「类目：推理」且 URL 同步 `?category=推理`；
  - 书架：网格 9 张（含 1 本 AI 助手添加）、层板 3 层 9 本；移出按钮为弱化图标；
  - 移动端 390×844：5 页均无横向溢出，首页标题正常换行（宽 314px / 高 63px）；抽屉打开时 `body` 滚动锁定、可关闭；
  - 5 个页面正文自动扫描均无 Spark / PySpark / ALS / RMSE / MAE / `use_profile` / `tool_trace` / Mock / `book_id` / 贝叶斯 / 向量 等字样。
- [x] **方案 B（答辩演示入口）回归**（2026-12-29）：
  - `/analytics`：5 个 KPI（2,025 本 / 122,540 条 / 5,000 人 / 6,661 条 / 3.89★）、ALS 卡（RMSE 0.8421、MAE 0.6513、评估 6,420 行、rank 16 / maxIter 10 / regParam 0.1）、6 个可折叠面板（类目分布 26 行、评分 5 档、作者 10、年代 5、公式 5 种 strategy、4 个工具）；默认展开前 2 个，点开「推荐与检索融合公式」「Agent 工具与调用轨迹」正常，`aside nav` 仍只有 5 项，演示入口单独在「答辩演示」分组；
  - AI 导读：默认关闭时无思考过程模块、正文无 `tool_trace / used_profile / search_books / get_book_detail` 字样；打开开关后 `ask_user` 轮显示 1 步（`ask_user` + 参数 JSON + `used_profile = true`），点「烧脑推理小说」后显示 2 步（`search_books` / `get_book_detail`），最新一条自动展开；刷新后开关状态与历史消息的 trace 仍正常（第一条折叠、最后一条展开）；关闭开关后全部隐藏且技术词扫描为 0；
  - 移动端 390×844：`/analytics` 与 `/chat` 无横向溢出，抽屉内「数据与算法 演示」入口可见，思考过程开关独占一行（宽 326px）。
- [x] **25 类筛选 + 详情三级标签回归**（2026-12-29，依据 v2.1 `book_topics.csv`）：
  - 首页 / 搜索 / 榜单的类目面板均为 26 项（全部 + 25 类），不含「影视音乐」；搜索选「推理」仍正常写入 `?category=推理` 并生成可移除 chip；
  - 详情弹层：`活着` 显示「中国文学 命运与悲剧 家庭与亲情 时代与社会 理想与人生 苦难人生 家庭悲剧 时代变迁 生命韧性」；切到相似书《平凡的世界》标签随之更新为「中国文学 日常生活 时代与社会 现实主义文学 城乡生活 社会变迁 普通人 现实主义」；
  - 标签快照懒加载为独立 chunk（`bookTopics` 约 167KB / gzip 80.6KB），不拖慢首屏；生成脚本 `scripts/gen-book-topics.mjs`。

- [x] **P2 视觉增强回归**（2026-12-30，无头 Chrome 1440×1000 与 390×844）：
  - 首页：今天书单大卡（来自书架最近一本）正常，网格去重；`GET /favicon.svg` 生效，侧栏/抽屉/空状态使用品牌符号；
  - 取色：`extractCoverColor` 对测试图返回 `#c0392b`，坏图返回 `null`；卡片 hover `box-shadow` 使用类目/封面色光晕；详情头部色晕 `backgroundColor` 随主题切换；
  - FLIP：点今日书单封面打开详情，头部封面 `getAnimations()` 捕获到 320ms 动画；详情标题/标签/操作条正常（「打开原条目」「复制 NeoDB 链接」）；
  - 飞书：点「加入书架」后捕获到 1 个 `position:fixed; z-index:80` 的封面克隆体，随后移除；书架角标 8→9；
  - 深色模式：手动切换后 `<html class="dark">`，`body` 背景 `rgb(15,21,19)`、卡片 `rgb(30,36,33)`、文字 `rgb(237,232,220)`、主按钮 `rgb(31,111,95)`；首页 / 榜单 / 搜索 / 书架 / AI 导读 / 详情 / 数据与算法 / 移动端 8 张深色截图核对无溢出、对比可读；无 localStorage 时跟随系统 `prefers-color-scheme`（dark/light 均正确）；
  - 详情标签仍正常（《活着》显示「中国文学 命运与悲剧 家庭与亲情 时代与社会 理想与人生 苦难人生 家庭悲剧 时代变迁 生命韧性」）；类目面板仍 26 项（全部 + 25 类）；
  - `npm run build` 零报错（主包 gzip 约 86.6KB；`bookTopics` 懒加载 chunk 不变）。

- [x] **P3 读者个性化回归**（2026-12-30，无头 Chrome 1440×1000，PC 端；不包含移动端专项）：
  - 书架「你的阅读构成」：3 张卡、环图 4 段（编程 4 / 经典名著 2 / 投资 2）、词云 18 个主题（如「家族与世代」24px 起）、年代 5 行（2010–2019 为 7 本最集中），收起/展开生效；页面无横向溢出；
  - 书脊视图：8 个书脊高宽各不同（如 34×242、42×216），立在木层板上；点击后 `is-pulling` 抽出动画生效；
  - 抽屉：`left=860 / width=580 / height=1000`（1440 视口），书脊 → 抽屉；《代码整洁之道》主类目后直接跟「软件工程 整洁代码 代码质量 编程规范 软件维护」；相似书 6 本，点击切换为《深入理解计算机系统》且滚动回顶；Esc 关闭、`body` 滚动恢复；
  - 翻页音效：默认 `stored=null / aria-checked=false`；点击后 `stored=1 / true`；打开抽屉与切换相似书时触发；
  - 搜索个性化：聚焦后弹出面板，含最近搜过 2 个、常逛主题 10 个、常读类目 3 个；点击「家族与世代」→ 命中《红楼梦》《百年孤独》2 本，最近搜过新增该项；无结果「梵高星空密码」→ 显示 6 个相近/常逛主题 chips 与两个操作按钮；
  - 深色模式：修复了 `:global(.dark)` 作用域样式误伤根元素的问题（`html` opacity 恢复 1），书架/书脊/抽屉/搜索面板深色截图对比正常；遮罩固定为深色，不再随 `ink` 配色反转；
  - `npm run build` 零报错（主包 gzip 约 88KB，`bookTopics` 仍为按需 chunk；Mock 搜索命中标签时才加载标签快照）。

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

1. **首页**（开场页，默认 `编程与投资读者`）：指出顶部问候、阅读速览与每本书的推荐理由；点一次「换一批」→ 书单整体换新。
2. 点侧栏左下角账号卡片，切换到 `推理悬疑迷`：首页问候与推荐流立刻变成推理 / 武侠向，侧栏书架角标随之变化。
3. **榜单**页：切换「综合口碑榜 / 高分榜 / 热度榜」与类目筛选。
4. **AI 导读**：先点 `最近想看点有意思的书` → 出现 4 个可点方向（先追问再推荐）；点「烧脑推理小说」→ 两张带 `#1 #2` 的书卡；再说 `把第二本加到我的书架` → 绿色「已将《…》加入你的书架」+ 侧栏角标 +1；页内右上角「开启新对话」可清空重来。
5. 切到 **我的书架**：先看顶部「你的阅读构成」（类目环图、主题词云、年代分布），点一个主题词云可跳搜索；再点右上角「书脊」看一层层立在木层板上的书脊；点任意书脊，书本先被「抽出」，右侧滑入详情抽屉（简介、二三级标签、打开原条目、读者短评、相似书）；按 Esc 把书放回书架。侧栏底部可顺手打开「翻页音效」听纸页声（默认关）。
6. 回到 AI 导读，把顶部「参考我的书架与搜索记录」关掉，再问 `推荐适合我的书` → 对比开 / 关两种推荐结果，说明个性化可关闭。
7. **智能搜索**：点一下搜索框，展示「最近搜过 / 常逛主题 / 常读类目」面板；点「常逛主题」任一主题直接搜；输入不存在的词（如 `梵高星空密码`）查看无结果时的相近主题引导。
8. **答辩加分区**：AI 导读页右上角打开「查看思考过程」→ 最新回答下方「收起思考过程 · N 步工具调用」自动展开，逐条念工具名（`search_books` / `get_book_detail` / `ask_user` / `add_to_shelf`）、参数与摘要；随后点侧栏底部「答辩演示 → 数据与算法」→ 展示 PySpark 规模、ALS 的 RMSE / MAE 与评估样本，再点开「推荐与检索融合公式」「Agent 工具与调用轨迹」；结束后关掉「查看思考过程」即恢复读者视角。

---

## 十、已知限制与后续可做

- 对话为普通 JSON 同步响应（按契约**不做 SSE 流式输出**）；真实 DeepSeek 响应通常需 2~6 秒，页面已提供「正在帮你翻书、查口碑…」思考态，若后端更慢可考虑在后端优化或前端加超时提示（当前 fetch 无超时限制）。
- 真实封面与端到端联调待 A / C 产出到位后进行。
- Mock 数据中的统计数字仅为演示结构，最终答辩请以真实 `data/spark_analytics.json` 为准。
- 版本记录：左侧栏读者视角改版 + P0/P1 视觉优化为 commit `c299426`；方案 B（`/analytics`「数据与算法」页 + AI 导读「查看思考过程」开关）为 commit `8771352`；25 类筛选 + 详情二三级标签为 commit `d95b7c2`；以上均已推送至 `origin/feat/frontend`。**P2 视觉增强（深色模式 / 取色光晕 / 飞书 / 今日书单 / 品牌 Logo / 文案统一）与 P3 读者个性化（阅读构成 / 搜索个性化 / 书脊视图 + 右侧抽书抽屉 / 翻页音效）当前仅在本地工作区，未提交未推送**。注：详情改为 Drawer 后，原先的「封面 FLIP 放大」由抽屉滑入 + 书脊抽出替代。
- `data/recommend/` 数据集按 `.gitignore` 不进入 Git，仅保留在各成员本地。
