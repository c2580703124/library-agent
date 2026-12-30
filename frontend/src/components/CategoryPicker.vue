<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Check, ChevronDown, X } from 'lucide-vue-next'
import { ALL_CATEGORIES, categoryTheme } from '@/utils/category'

const props = defineProps({
  modelValue: { type: String, default: '' },
  categories: { type: Array, default: () => ALL_CATEGORIES },
  // { 类目名: 书量 }
  counts: { type: Object, default: () => ({}) },
  placeholder: { type: String, default: '全部类目' },
  allowAll: { type: Boolean, default: true },
  ariaLabel: { type: String, default: '选择类目' },
})
const emit = defineEmits(['update:modelValue'])

const open = ref(false)
const wrapRef = ref(null)
const triggerRef = ref(null)

const currentLabel = computed(() => props.modelValue || props.placeholder)

function toggle() {
  open.value = !open.value
}

function close(returnFocus = false) {
  if (!open.value) return
  open.value = false
  if (returnFocus) nextTick(() => triggerRef.value?.focus())
}

function pick(value) {
  emit('update:modelValue', value)
  close(true)
}

function onDocClick(e) {
  if (!open.value) return
  const el = wrapRef.value
  if (el && !el.contains(e.target)) close()
}

function onKey(e) {
  if (e.key === 'Escape' && open.value) {
    e.stopPropagation()
    close(true)
  }
}

watch(open, (v) => {
  if (v) document.body.style.overflow = 'hidden'
  else if (document.body.style.overflow === 'hidden') document.body.style.overflow = ''
})

onMounted(() => {
  document.addEventListener('mousedown', onDocClick)
  document.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick)
  document.removeEventListener('keydown', onKey)
  if (document.body.style.overflow === 'hidden') document.body.style.overflow = ''
})
</script>

<template>
  <div ref="wrapRef" class="relative inline-block">
    <button
      ref="triggerRef"
      type="button"
      class="inline-flex h-9 items-center gap-2 rounded-full border border-ink/10 bg-paper-card/80 px-3.5 text-caption font-medium text-ink-soft transition duration-150 ease-smooth hover:border-brand-300 hover:text-brand-700"
      :aria-expanded="open"
      aria-haspopup="listbox"
      :aria-label="ariaLabel"
      @click="toggle"
    >
      <span
        v-if="modelValue"
        class="h-2 w-2 rounded-full"
        :style="{ backgroundColor: categoryTheme(modelValue).from }"
      />
      <span class="max-w-[10rem] truncate">{{ currentLabel }}</span>
      <ChevronDown class="h-3.5 w-3.5 shrink-0 transition-transform duration-150" :class="{ 'rotate-180': open }" />
    </button>

    <!-- 移动端：半透明遮罩 -->
    <div
      v-if="open"
      class="fixed inset-0 z-40 bg-ink/40 backdrop-blur-sm sm:hidden"
      aria-hidden="true"
      @click="close(true)"
    />

    <Transition name="pop">
      <div
        v-if="open"
        class="fixed inset-x-3 bottom-3 z-50 rounded-2xl border border-ink/5 bg-paper-card p-2 shadow-lift sm:absolute sm:inset-auto sm:right-0 sm:top-full sm:z-40 sm:mt-2 sm:w-[360px] sm:max-w-[calc(100vw-2rem)]"
        role="listbox"
        :aria-label="ariaLabel"
      >
          <div class="flex items-center justify-between px-2 pb-1.5 pt-1">
            <p class="text-caption font-semibold tracking-wide text-ink-faint">选择类目</p>
            <button type="button" class="btn-icon h-7 w-7" aria-label="关闭类目选择" @click="close(true)">
              <X class="h-4 w-4" />
            </button>
          </div>

          <button
            v-if="allowAll"
            type="button"
            role="option"
            :aria-selected="!modelValue"
            class="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-[12.5px] transition-colors duration-150"
            :class="!modelValue ? 'bg-brand-50 font-medium text-brand-800' : 'text-ink-soft hover:bg-ink/5'"
            @click="pick('')"
          >
            <span class="h-2 w-2 rounded-full bg-ink/30" />
            <span>全部类目</span>
            <Check v-if="!modelValue" class="ml-auto h-3.5 w-3.5 text-brand-700" />
          </button>

          <div class="mt-0.5 grid max-h-[min(52vh,300px)] grid-cols-2 gap-0.5 overflow-y-auto p-0.5 scrollbar-thin sm:grid-cols-3">
            <button
              v-for="c in categories"
              :key="c"
              type="button"
              role="option"
              :aria-selected="modelValue === c"
              class="flex items-center gap-2 rounded-lg px-2 py-2 text-left text-[12.5px] transition-colors duration-150"
              :class="modelValue === c ? 'bg-brand-50 font-medium text-brand-800' : 'text-ink-soft hover:bg-ink/5 hover:text-ink'"
              @click="pick(c)"
            >
              <span class="h-2 w-2 shrink-0 rounded-full" :style="{ backgroundColor: categoryTheme(c).from }" />
              <span class="truncate">{{ c }}</span>
              <span
                v-if="counts[c] !== undefined"
                class="ml-auto text-micro text-ink-faint tabular-nums"
              >{{ counts[c] }}</span>
            </button>
          </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.pop-enter-active,
.pop-leave-active {
  transition: opacity 0.16s ease, transform 0.16s cubic-bezier(0.22, 1, 0.36, 1);
}
.pop-enter-from,
.pop-leave-to {
  opacity: 0;
  transform: translateY(4px) scale(0.98);
}
</style>
