<script setup>
const year = new Date().getFullYear()
</script>

<template>
  <footer class="mt-14 border-t border-ink/10">
    <div
      class="mx-auto flex w-full max-w-[1240px] flex-col gap-1.5 px-4 py-6 text-[12px] leading-relaxed text-ink-faint sm:flex-row sm:items-center sm:justify-between sm:px-8"
    >
      <span>© {{ year }} 拾页 · 智能图书馆 — 读一本好书，从被理解开始。</span>
      <span>
        书目、简介与短评数据来自
        <a
          href="https://neodb.social/developer/"
          target="_blank"
          rel="noopener noreferrer"
          class="font-medium text-brand-700 underline decoration-brand-300 underline-offset-2 hover:text-brand-800"
        >
          NeoDB API
        </a>
        ，仅用于学习与演示。
      </span>
    </div>
  </footer>
</template>
