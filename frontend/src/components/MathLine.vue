<script setup>
import { computed } from 'vue'
import katex from 'katex'
import 'katex/dist/katex.min.css'

const props = defineProps({ tex: {type: String, required: true} })
// Only local templates and numeric operands enter the renderer.
const formula = computed(() => katex.renderToString(props.tex, {
  displayMode: true, throwOnError: true, trust: false, output: 'htmlAndMathml'
}))
</script>

<template>
  <div class="mathline" v-html="formula" />
</template>

<style scoped>
.mathline{max-width:100%;min-width:0;overflow-x:auto;overflow-y:hidden;padding:6px 1px;color:#241b36;font-size:1em;scrollbar-width:thin}
.mathline :deep(.katex-display){margin:0;min-width:max-content}
.mathline :deep(.katex){font-size:1.16em;line-height:1.28}
.mathline :deep(.katex *){box-sizing:content-box}
@media(max-width:480px){.mathline{font-size:12.5px}}
</style>
