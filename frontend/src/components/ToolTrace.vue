<script setup>
import { ref } from 'vue'
import { ChevronDown, ListTree } from 'lucide-vue-next'

const props = defineProps({
  trace: { type: Array, default: () => [] },
  // 本轮是否参考了用户画像（used_profile）
  usedProfile: { type: Boolean, default: null },
  // 最后一条回答自动展开，方便答辩时直接看到思考过程
  defaultOpen: { type: Boolean, default: false },
})

const open = ref(props.defaultOpen)

function hasArgs(step) {
  return step?.args && typeof step.args === 'object' && Object.keys(step.args).length > 0
}

function prettyArgs(args) {
  try {
    return JSON.stringify(args, null, 2)
  } catch {
    return String(args)
  }
}
</script>

<template>
  <div class="rounded-xl border border-ink/10 bg-paper-soft/70">
    <button
      type="button"
      class="flex w-full items-center gap-2 px-3 py-2 text-left transition-colors duration-150 ease-smooth hover:text-brand-800"
      :aria-expanded="open"
      @click="open = !open"
    >
      <ListTree class="h-3.5 w-3.5 shrink-0 text-brand-600" />
      <span class="text-caption font-medium text-ink-soft">{{ open ? '收起思考过程' : '查看思考过程' }}</span>
      <span class="rounded-full bg-paper-card px-1.5 py-0.5 text-micro text-ink-faint ring-1 ring-ink/5">
        {{ trace.length }} 步工具调用
      </span>
      <ChevronDown
        class="ml-auto h-3.5 w-3.5 shrink-0 text-ink-faint transition-transform duration-200 ease-smooth"
        :class="{ 'rotate-180': open }"
      />
    </button>

    <div
      class="grid transition-[grid-template-rows] duration-300 ease-smooth"
      :class="open ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]'"
      :inert="!open ? '' : undefined"
    >
      <div class="overflow-hidden">
        <div class="border-t border-ink/5 px-3 pb-3 pt-2.5">
          <ol class="space-y-2.5">
            <li v-for="(step, i) in trace" :key="i" class="flex gap-2.5">
              <span
                class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-700 text-micro font-bold text-white tabular-nums"
              >
                {{ i + 1 }}
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <code class="rounded bg-paper-card px-1.5 py-0.5 font-mono text-[11.5px] font-semibold text-brand-800 ring-1 ring-ink/5">
                    {{ step.tool || 'tool' }}
                  </code>
                  <span class="text-caption leading-relaxed text-ink-soft">{{ step.summary || '已调用工具' }}</span>
                </div>
                <pre
                  v-if="hasArgs(step)"
                  class="mt-1.5 overflow-x-auto whitespace-pre-wrap break-words rounded-lg bg-paper-card/80 px-2.5 py-2 font-mono text-[11px] leading-relaxed text-ink-soft ring-1 ring-ink/5 scrollbar-thin"
                >{{ prettyArgs(step.args) }}</pre>
              </div>
            </li>
          </ol>
          <p
            v-if="usedProfile !== null && usedProfile !== undefined"
            class="mt-2.5 border-t border-ink/5 pt-2 text-micro leading-relaxed text-ink-faint"
          >
            本轮 used_profile = <span class="font-mono">{{ usedProfile ? 'true' : 'false' }}</span>
            （{{ usedProfile ? '参考了书架与最近搜索' : '未参考画像，仅按本轮对话推荐' }}）
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
