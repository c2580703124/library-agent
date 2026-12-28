<script setup>
import { BookOpen, Github, Database, ExternalLink } from 'lucide-vue-next'

const year = new Date().getFullYear()
</script>

<template>
  <footer class="mt-16 border-t border-ink/5 bg-paper-deep/70">
    <div class="page-shell py-10">
      <div class="grid gap-8 md:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <div class="flex items-center gap-2.5">
            <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-700 text-white">
              <BookOpen class="h-4 w-4" />
            </span>
            <span class="font-serif text-base font-bold text-ink">拾页 · AI Agent 智能图书馆</span>
          </div>
          <p class="mt-3 max-w-md text-[13px] leading-relaxed text-ink-soft">
            离线 PySpark MLlib ALS 协同过滤 + 在线向量检索与类目三路融合推荐，再由 DeepSeek 原生 Tool Calling
            导读 Agent 完成追问、检索、读短评与加书架，通俗呈现「会推荐、会解释、能动手」的图书馆助手。
          </p>
        </div>

        <div>
          <h4 class="text-[12px] font-semibold uppercase tracking-[0.16em] text-ink-faint">数据来源声明</h4>
          <p class="mt-3 text-[13px] leading-relaxed text-ink-soft">
            本项目书目、简介、封面元数据与读者短评来自
            <a
              href="https://neodb.social/developer/"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
            >
              NeoDB API
            </a>
            ，仅用于课程实训与本地原型演示。使用前请参阅
            <a
              href="https://neodb.social/pages/terms/"
              target="_blank"
              rel="noopener noreferrer"
              class="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
            >
              NeoDB 开发者须知
            </a>
            。各书籍详情页均保留原条目链接。
          </p>
        </div>

        <div>
          <h4 class="text-[12px] font-semibold uppercase tracking-[0.16em] text-ink-faint">技术栈</h4>
          <ul class="mt-3 space-y-1.5 text-[13px] text-ink-soft">
            <li class="flex items-center gap-1.5"><Database class="h-3.5 w-3.5 text-brand-600" />PySpark 3.5 · MLlib ALS</li>
            <li class="flex items-center gap-1.5"><Database class="h-3.5 w-3.5 text-brand-600" />FastAPI · SQLite · NumPy</li>
            <li class="flex items-center gap-1.5"><ExternalLink class="h-3.5 w-3.5 text-brand-600" />DeepSeek deepseek-flash</li>
            <li class="flex items-center gap-1.5"><Github class="h-3.5 w-3.5 text-brand-600" />Vue 3 · Vite · Tailwind CSS</li>
          </ul>
        </div>
      </div>

      <div class="mt-8 flex flex-col gap-2 border-t border-ink/5 pt-5 text-[12px] text-ink-faint sm:flex-row sm:items-center sm:justify-between">
        <span>© {{ year }} 拾页智能图书馆 · 四人实训小组协作项目（Role D 前端界面与答辩演示）</span>
        <span>全站评分采用 5 星制 · 26 个官方主类目 · 数据仅作教学演示</span>
      </div>
    </div>
  </footer>
</template>
