<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  BookOpen,
  Home,
  BarChart3,
  Search,
  Bookmark,
  Sparkles,
  ChevronDown,
  Plus,
  Check,
  Menu,
  X,
  Loader2,
} from 'lucide-vue-next'
import { USE_MOCK } from '@/api/client'
import {
  store,
  currentUser,
  switchUser,
  createAndSwitchUser,
  showToast,
} from '@/store/app'

const route = useRoute()
const router = useRouter()

const navItems = [
  { to: '/', label: '首页发现', icon: Home },
  { to: '/rankings', label: '榜单与 Spark 分析', icon: BarChart3 },
  { to: '/search', label: '智能搜索', icon: Search },
  { to: '/shelf', label: '我的书架', icon: Bookmark },
  { to: '/chat', label: 'AI 导读舱', icon: Sparkles },
]

const me = computed(() => currentUser())
const menuOpen = ref(false)
const mobileOpen = ref(false)
const creating = ref(false)
const switching = ref(false)
const form = ref({ username: '', persona: '' })

const avatarPalette = ['bg-brand-700', 'bg-amber-500', 'bg-[#4a3b6b]', 'bg-[#2d7d7a]', 'bg-[#8c2f2f]', 'bg-[#385a7c]']
const avatarClass = computed(() => avatarPalette[((me.value?.id || 1) - 1) % avatarPalette.length])
const avatarChar = computed(() => (me.value?.username || '读').slice(0, 1))

function isActive(item) {
  if (item.to === '/') return route.path === '/'
  return route.path.startsWith(item.to)
}

function closeAll() {
  menuOpen.value = false
  mobileOpen.value = false
}

watch(
  () => route.fullPath,
  () => closeAll(),
)

async function onSwitch(user) {
  if (user.id === store.currentUserId) {
    menuOpen.value = false
    return
  }
  switching.value = true
  try {
    await switchUser(user.id)
    menuOpen.value = false
    showToast(`已切换为「${user.username}」`, 'success')
  } catch (err) {
    showToast(err?.message || '切换账号失败', 'error')
  } finally {
    switching.value = false
  }
}

async function onCreate() {
  const username = form.value.username.trim()
  if (!username) {
    showToast('请先输入昵称', 'error')
    return
  }
  if (username.length > 32) {
    showToast('昵称最长 32 个字符', 'error')
    return
  }
  creating.value = true
  try {
    const { user, created } = await createAndSwitchUser(username, form.value.persona.trim())
    form.value = { username: '', persona: '' }
    menuOpen.value = false
    showToast(created ? `已创建账号「${user.username}」` : `已切换到已有账号「${user.username}」`, 'success')
    router.push('/')
  } catch (err) {
    showToast(err?.message || '创建账号失败', 'error')
  } finally {
    creating.value = false
  }
}

// Esc 关闭弹层
function onKey(e) {
  if (e.key === 'Escape') closeAll()
}
onMounted(() => document.addEventListener('keydown', onKey))
onBeforeUnmount(() => document.removeEventListener('keydown', onKey))
</script>

<template>
  <header class="sticky top-0 z-40 border-b border-ink/5 bg-paper/85 backdrop-blur-md">
    <div class="page-shell flex h-16 items-center gap-3">
      <!-- 品牌 -->
      <RouterLink to="/" class="group flex shrink-0 items-center gap-2.5" @click="closeAll">
        <span
          class="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white shadow-[0_6px_16px_-6px_rgba(31,101,87,0.8)] transition-transform group-hover:-rotate-3"
        >
          <BookOpen class="h-[18px] w-[18px]" />
        </span>
        <span class="leading-tight">
          <span class="block font-serif text-[17px] font-bold tracking-tight text-ink">拾页</span>
          <span class="block text-[10px] tracking-[0.2em] text-ink-faint">智能图书馆</span>
        </span>
      </RouterLink>

      <!-- 桌面导航 -->
      <nav class="ml-4 hidden items-center gap-0.5 lg:flex">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="relative flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors"
          :class="isActive(item) ? 'bg-brand-50 text-brand-800' : 'text-ink-soft hover:bg-ink/5 hover:text-ink'"
        >
          <component :is="item.icon" class="h-4 w-4" />
          <span>{{ item.label }}</span>
          <span
            v-if="item.to === '/shelf' && store.shelfCount > 0"
            class="ml-0.5 rounded-full px-1.5 py-0.5 text-[10px] font-bold leading-none tabular-nums"
            :class="isActive(item) ? 'bg-brand-700 text-white' : 'bg-amber-100 text-amber-600'"
          >
            {{ store.shelfCount }}
          </span>
        </RouterLink>
      </nav>

      <div class="ml-auto flex items-center gap-2">
        <!-- 数据模式提示 -->
        <span
          class="hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium md:inline-flex"
          :class="USE_MOCK ? 'border-amber-200 bg-amber-100/60 text-amber-600' : 'border-brand-200 bg-brand-50 text-brand-700'"
          :title="USE_MOCK ? 'VITE_USE_MOCK=true：使用本地 Mock 数据' : 'VITE_USE_MOCK=false：已连接 FastAPI 后端'"
        >
          <span class="h-1.5 w-1.5 rounded-full" :class="USE_MOCK ? 'bg-amber-500' : 'bg-emerald-500'" />
          {{ USE_MOCK ? 'Mock 演示' : '已连后端' }}
        </span>

        <!-- 用户切换器 -->
        <div class="relative">
          <button
            type="button"
            class="flex items-center gap-2 rounded-full border border-ink/10 bg-white/80 py-1 pl-1 pr-2.5 transition hover:border-brand-300"
            :aria-expanded="menuOpen"
            @click="menuOpen = !menuOpen"
          >
            <span
              class="flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold text-white"
              :class="avatarClass"
            >
              {{ avatarChar }}
            </span>
            <span class="hidden max-w-[112px] truncate text-[13px] font-medium text-ink sm:block">
              {{ me?.username || '加载中…' }}
            </span>
            <ChevronDown class="h-3.5 w-3.5 text-ink-faint transition-transform" :class="{ 'rotate-180': menuOpen }" />
          </button>

          <template v-if="menuOpen">
            <div class="fixed inset-0 z-40" @click="menuOpen = false" />
            <div class="card absolute right-0 z-50 mt-2 w-[300px] animate-pop-in p-2 shadow-lift">
              <p class="px-2 pb-1.5 pt-1 text-[11px] font-semibold tracking-wider text-ink-faint">
                切换演示账号（真实用户映射）
              </p>
              <div class="max-h-[260px] space-y-0.5 overflow-y-auto scrollbar-thin">
                <button
                  v-for="u in store.users"
                  :key="u.id"
                  type="button"
                  class="flex w-full items-start gap-2.5 rounded-xl px-2 py-2 text-left transition-colors"
                  :class="u.id === store.currentUserId ? 'bg-brand-50' : 'hover:bg-ink/5'"
                  :disabled="switching"
                  @click="onSwitch(u)"
                >
                  <span
                    class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white"
                    :class="avatarPalette[(u.id - 1) % avatarPalette.length]"
                  >
                    {{ u.username.slice(0, 1) }}
                  </span>
                  <span class="min-w-0 flex-1">
                    <span class="flex items-center gap-1.5">
                      <span class="truncate text-[13px] font-semibold text-ink">{{ u.username }}</span>
                      <span
                        v-if="u.dataset_user_id"
                        class="shrink-0 rounded bg-ink/5 px-1 py-0.5 text-[10px] text-ink-faint tabular-nums"
                      >
                        #{{ u.dataset_user_id }}
                      </span>
                    </span>
                    <span class="mt-0.5 block text-[11px] leading-snug text-ink-faint line-clamp-2">
                      {{ u.persona || '自定义读者，暂无画像说明' }}
                    </span>
                  </span>
                  <Check v-if="u.id === store.currentUserId" class="mt-1 h-4 w-4 shrink-0 text-brand-700" />
                </button>
              </div>

              <div class="my-2 h-px bg-ink/5" />

              <div class="px-1.5 pb-1">
                <p class="mb-1.5 text-[11px] font-semibold tracking-wider text-ink-faint">新建轻量账号（免密码）</p>
                <input
                  v-model="form.username"
                  class="input !py-2 text-[13px]"
                  placeholder="昵称，如：小明"
                  maxlength="32"
                  @keydown.enter.prevent="onCreate"
                />
                <input
                  v-model="form.persona"
                  class="input mt-1.5 !py-2 text-[13px]"
                  placeholder="一句话画像（可选），如：喜欢绘本与随笔"
                  maxlength="120"
                  @keydown.enter.prevent="onCreate"
                />
                <button
                  type="button"
                  class="btn-primary mt-2 w-full !py-2 text-[13px]"
                  :disabled="creating"
                  @click="onCreate"
                >
                  <Loader2 v-if="creating" class="h-4 w-4 animate-spin" />
                  <Plus v-else class="h-4 w-4" />
                  {{ creating ? '创建中…' : '创建并切换' }}
                </button>
              </div>
            </div>
          </template>
        </div>

        <!-- 移动端菜单按钮 -->
        <button
          type="button"
          class="flex h-9 w-9 items-center justify-center rounded-lg border border-ink/10 bg-white/80 text-ink-soft lg:hidden"
          aria-label="打开导航"
          @click="mobileOpen = !mobileOpen"
        >
          <X v-if="mobileOpen" class="h-5 w-5" />
          <Menu v-else class="h-5 w-5" />
        </button>
      </div>
    </div>

    <!-- 移动端导航面板 -->
    <transition name="fade-slide">
      <nav v-if="mobileOpen" class="border-t border-ink/5 bg-paper-card px-4 py-3 lg:hidden">
        <div class="mx-auto grid max-w-[1240px] grid-cols-1 gap-1 sm:grid-cols-2">
          <RouterLink
            v-for="item in navItems"
            :key="item.to"
            :to="item.to"
            class="flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-medium"
            :class="isActive(item) ? 'bg-brand-50 text-brand-800' : 'text-ink-soft hover:bg-ink/5'"
          >
            <component :is="item.icon" class="h-4 w-4" />
            <span>{{ item.label }}</span>
            <span
              v-if="item.to === '/shelf' && store.shelfCount > 0"
              class="ml-auto rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-600"
            >
              {{ store.shelfCount }}
            </span>
          </RouterLink>
        </div>
      </nav>
    </transition>
  </header>
</template>
