<script setup>
import { computed } from 'vue'

const props = defineProps({ text: { type: String, default: '' } })

// 捕获组保留成对星号内的文字，奇数项为重点。只解析同一行，避免未闭合标记影响后续书目。
const parts = computed(() => (props.text || '').split(/\*\*([^*\r\n]+)\*\*/))
</script>

<template>
  <span class="whitespace-pre-line [overflow-wrap:anywhere]">
    <template v-for="(part, index) in parts" :key="index">
      <strong v-if="index % 2" class="font-bold text-brand-700">{{ part }}</strong>
      <template v-else>{{ part }}</template>
    </template>
  </span>
</template>
