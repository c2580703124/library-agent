<script setup>
// 拾页品牌符号：翻起一角的书页 + 琥珀书签。currentColor 控制书页颜色，书签固定琥珀色。
defineProps({
  title: { type: String, default: '' },
})
</script>

<template>
  <svg
    viewBox="0 0 32 32"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    class="shrink-0"
    :role="title ? 'img' : undefined"
    :aria-label="title || undefined"
    :aria-hidden="title ? undefined : 'true'"
  >
    <!-- 左页 -->
    <path
      d="M5.8 9.4c3.3-.9 6.3-.4 9.1 1.4v13.5c-2.8-1.7-5.8-2.2-9.1-1.5V9.4Z"
      fill="currentColor"
      fill-opacity=".95"
    />
    <!-- 右页（向内翻起一点弧度） -->
    <path
      d="M26.2 9.4c-3-.8-5.8-.4-8.3 1.1a4.1 4.1 0 0 1 2.5 3.6l.8 8.6c1.4-.6 3-.9 5-.7V9.4Z"
      fill="currentColor"
      fill-opacity=".62"
    />
    <!-- 翻起的书页 -->
    <path
      d="M17.9 10.5c1.5-1.3 3.3-2.2 5.4-2.8-.9 1.5-1.5 3.2-1.7 5.1-1.2-1-2.4-1.8-3.7-2.3Z"
      fill="currentColor"
      fill-opacity=".38"
    />
    <!-- 琥珀书签 -->
    <path d="M17.4 4.4h3.7v7.9l-1.85-1.25L17.4 12.3V4.4Z" fill="#e0a44a" />
    <!-- 书脊折线 -->
    <path
      d="M16.1 10.9v12.9"
      stroke="currentColor"
      stroke-opacity=".45"
      stroke-width="1"
      stroke-linecap="round"
    />
  </svg>
</template>
