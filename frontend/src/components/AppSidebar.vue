<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Home,
  Sparkles,
  Trophy,
  Search,
  Bookmark,
  ChevronUp,
  Plus,
  Check,
  Menu,
  X,
  Loader2,
  Database,
  Orbit,
  Sun,
  Moon,
  Volume2,
  VolumeX,
} from 'lucide-vue-next'
import { store, currentUser, switchUser, createAndSwitchUser, showToast } from '@/store/app'
import { cleanPersona, friendlyError } from '@/utils/format'
import { isDark, toggleTheme } from '@/utils/theme'
import { soundOn, toggleSound } from '@/utils/sound'
import BrandMark from './BrandMark.vue'

const route = useRoute()
const router = useRouter()

const navItems = [
  { to: '/', label: '首页', icon: Home },
  { to: '/chat', label: 'AI 导读', icon: Sparkles },
  { to: '/rankings', label: '榜单', icon: Trophy },
  { to: '/search', label: '智能搜索', icon: Search },
  { to: '/shelf', label: '我的书架', icon: Bookmark, showCount: true },
]

// 低干扰的答辩演示入口：不混入普通读者导航，单独分组放在侧栏底部
const demoItems = [
  { to: '/algorithm', label: '推荐原理', icon: Orbit },
  { to: '/analytics', label: '数据与算法', icon: Database },
]

const me = computed(() => currentUser())
const personaLine = computed(() => cleanPersona(me.value?.persona) || '爱读书的读者')
const accountOpen = ref(false)
const mobileOpen = ref(false)
const creating = ref(false)
const switching = ref(false)
const form = ref({ username: '', persona: '' })
const accountWrapRef = ref(null)
// 书架角标弹一下（书架数量变化时触发）
const badgePulse = ref(false)
let badgeTimer = null

const avatarPalette = ['bg-brand-700', 'bg-amber-500', 'bg-[#4a3b6b]', 'bg-[#2d7d7a]', 'bg-[#8c2f2f]', 'bg-[#385a7c]']
const avatarClass = computed(() => avatarPalette[((me.value?.id || 1) - 1) % avatarPalette.length])
const avatarChar = computed(() => (me.value?.username || '读').slice(0, 1))

function isActive(item) {
  if (item.to === '/') return route.path === '/'
  return route.path.startsWith(item.to)
}

function closeAll() {
  accountOpen.value = false
  mobileOpen.value = false
}

async function onSwitch(user) {
  if (user.id === store.currentUserId) {
    closeAll()
    return
  }
  switching.value = true
  try {
    await switchUser(user.id)
    closeAll()
    showToast(`已切换为「${user.username}」`, 'success')
  } catch (err) {
    showToast(friendlyError(err, '切换账号', '请再点一次重试'), 'error')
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
    closeAll()
    showToast(created ? `欢迎你，${user.username}` : `已切换到「${user.username}」`, 'success')
    router.push('/')
  } catch (err) {
    showToast(friendlyError(err, '创建账号', '请检查昵称后再试'), 'error')
  } finally {
    creating.value = false
  }
}

function onDocClick(e) {
  if (!accountOpen.value) return
  const el = accountWrapRef.value
  if (el && !el.contains(e.target)) accountOpen.value = false
}

function onKey(e) {
  if (e.key !== 'Escape') return
  accountOpen.value = false
  mobileOpen.value = false
}

onMounted(() => {
  document.addEventListener('mousedown', onDocClick)
  document.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  document.removeEventListener('mousedown', onDocClick)
  document.removeEventListener('keydown', onKey)
  if (badgeTimer) clearTimeout(badgeTimer)
  document.body.style.overflow = ''
})

watch(
  () => route.fullPath,
  () => closeAll(),
)

// 移动端抽屉打开时锁定背景滚动
watch(mobileOpen, (v) => {
  document.body.style.overflow = v ? 'hidden' : ''
})

// 书架数量变化 → 角标弹一下
watch(
  () => store.shelfCount,
  (n, old) => {
    if (old === undefined || n === old) return
    badgePulse.value = true
    if (badgeTimer) clearTimeout(badgeTimer)
    badgeTimer = setTimeout(() => (badgePulse.value = false), 300)
  },
)
</script>

<template>
  <!-- 移动端顶栏 -->
  <header
    class="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-ink/5 bg-paper/90 px-3 backdrop-blur-md lg:hidden"
  >
    <button
      type="button"
      class="flex h-9 w-9 items-center justify-center rounded-lg border border-ink/10 bg-paper-card/80 text-ink-soft"
      aria-label="打开导航"
      @click="mobileOpen = true"
    >
      <Menu class="h-5 w-5" />
    </button>
    <RouterLink to="/" class="flex items-center gap-2">
      <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-700 text-white">
        <BrandMark class="h-[19px] w-[19px]" />
      </span>
      <span class="font-serif text-[16px] font-bold tracking-tight text-ink">拾页 · 智能图书馆</span>
    </RouterLink>
    <button
      type="button"
      class="ml-auto flex h-9 w-9 items-center justify-center rounded-lg border border-ink/10 bg-paper-card/80 text-ink-soft transition duration-150 hover:border-brand-300 hover:text-brand-700"
      :aria-label="isDark ? '切换到浅色模式' : '切换到深色模式'"
      :title="isDark ? '切换到浅色模式' : '切换到深色模式'"
      @click="toggleTheme"
    >
      <Sun v-if="isDark" class="h-[18px] w-[18px]" />
      <Moon v-else class="h-[18px] w-[18px]" />
    </button>
  </header>

  <!-- 移动端抽屉（左滑入 220ms + 遮罩淡入） -->
  <Transition name="drawer">
    <div v-if="mobileOpen" class="fixed inset-0 z-50 lg:hidden">
      <div class="drawer-mask absolute inset-0 bg-ink/40 backdrop-blur-sm" @click="mobileOpen = false" />
      <aside
        class="drawer-panel absolute inset-y-0 left-0 flex w-[264px] max-w-[84vw] flex-col overflow-y-auto border-r border-ink/10 bg-paper-muted p-3 shadow-lift"
        role="dialog"
        aria-modal="true"
        aria-label="导航菜单"
      >
        <div class="mb-4 flex items-center justify-between px-1">
          <RouterLink to="/" class="flex items-center gap-2.5" @click="closeAll">
          <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white">
            <BrandMark class="h-[22px] w-[22px]" />
          </span>
          <span class="leading-tight">
            <span class="block font-serif text-[17px] font-bold tracking-tight text-ink">拾页</span>
            <span class="block text-[10px] tracking-[0.2em] text-ink-faint">智能图书馆</span>
          </span>
          </RouterLink>
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-lg text-ink-faint hover:bg-paper-card/70 hover:text-ink"
            aria-label="关闭导航"
            @click="mobileOpen = false"
          >
            <X class="h-5 w-5" />
          </button>
        </div>

        <nav class="flex flex-col gap-1">
          <RouterLink
            v-for="item in navItems"
            :key="`m-${item.to}`"
            :to="item.to"
            :aria-current="isActive(item) ? 'page' : undefined"
            class="relative flex items-center gap-2.5 rounded-xl py-2.5 pl-4 pr-3 text-[13.5px] font-medium transition duration-150 ease-smooth"
            :class="isActive(item) ? 'bg-paper-card text-brand-800 shadow-sm ring-1 ring-ink/5' : 'text-ink-soft hover:bg-paper-card/60'"
            @click="closeAll"
          >
            <span
              v-if="isActive(item)"
              class="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-700"
            />
            <component :is="item.icon" class="h-[18px] w-[18px]" :class="isActive(item) ? 'text-brand-700' : 'text-ink-faint'" />
            <span>{{ item.label }}</span>
            <span
              v-if="item.showCount && store.shelfCount"
              class="ml-auto rounded-full bg-amber-100 px-1.5 py-0.5 text-[10.5px] font-bold leading-none text-amber-600 tabular-nums"
              :class="{ 'animate-badge-pop': badgePulse }"
            >
              {{ store.shelfCount }}
            </span>
          </RouterLink>
        </nav>

        <!-- 答辩演示入口（移动端） -->
        <div class="mt-4 border-t border-ink/10 pt-3">
          <p class="px-2 pb-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-ghost">答辩演示</p>
          <RouterLink
            v-for="item in demoItems"
            :key="`md-${item.to}`"
            :to="item.to"
            :aria-current="isActive(item) ? 'page' : undefined"
            class="relative flex items-center gap-2.5 rounded-xl py-2 pl-4 pr-3 text-[12.5px] font-medium transition duration-150 ease-smooth"
            :class="isActive(item) ? 'bg-paper-card text-brand-800 shadow-sm ring-1 ring-ink/5' : 'text-ink-faint hover:bg-paper-card/60 hover:text-ink'"
            @click="closeAll"
          >
            <span
              v-if="isActive(item)"
              class="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-700"
            />
            <component :is="item.icon" class="h-4 w-4" :class="isActive(item) ? 'text-brand-700' : 'text-ink-faint'" />
            <span>{{ item.label }}</span>
            <span class="ml-auto rounded-full bg-ink/5 px-1.5 py-0.5 text-[9.5px] font-medium text-ink-faint">演示</span>
          </RouterLink>
        </div>

        <div class="mt-5 border-t border-ink/10 pt-3">
          <p class="px-2 pb-1.5 text-micro font-semibold tracking-wider text-ink-faint">切换账号</p>
          <div class="space-y-0.5">
            <button
              v-for="u in store.users"
              :key="`mu-${u.id}`"
              type="button"
              class="flex w-full items-center gap-2.5 rounded-xl px-2 py-2 text-left transition-colors duration-150"
              :class="u.id === store.currentUserId ? 'bg-paper-card shadow-sm ring-1 ring-ink/5' : 'hover:bg-paper-card/60'"
              :disabled="switching"
              @click="onSwitch(u)"
            >
              <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white" :class="avatarPalette[(u.id - 1) % avatarPalette.length]">
                {{ u.username.slice(0, 1) }}
              </span>
              <span class="min-w-0 flex-1">
                <span class="block truncate text-[13px] font-semibold text-ink">{{ u.username }}</span>
                <span class="mt-0.5 block text-caption leading-snug text-ink-faint line-clamp-2">
                  {{ cleanPersona(u.persona) || '爱读书的读者' }}
                </span>
              </span>
              <Check v-if="u.id === store.currentUserId" class="h-4 w-4 shrink-0 text-brand-700" />
            </button>
          </div>

          <div class="mt-3 px-1">
            <input
              v-model="form.username"
              class="input !py-2 text-[12.5px]"
              placeholder="或输入新昵称"
              aria-label="新昵称"
              maxlength="32"
              @keydown.enter.prevent="onCreate"
            />
            <button type="button" class="btn-primary mt-2 w-full !py-2 text-[12.5px]" :disabled="creating" @click="onCreate">
              <Loader2 v-if="creating" class="h-3.5 w-3.5 animate-spin" />
              <Plus v-else class="h-3.5 w-3.5" />
              {{ creating ? '创建中…' : '新建账号并切换' }}
            </button>
          </div>
        </div>
      </aside>
    </div>
  </Transition>

  <!-- 桌面侧栏 -->
  <aside
    class="sticky top-0 z-30 hidden h-screen w-[228px] shrink-0 flex-col border-r border-ink/10 bg-paper-muted px-3 py-4 lg:flex"
  >
    <div class="mb-5 flex items-center justify-between gap-2 px-1.5">
      <RouterLink to="/" class="flex items-center gap-2.5">
        <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-700 text-white shadow-[0_6px_16px_-6px_rgba(31,101,87,0.8)]">
          <BrandMark class="h-[22px] w-[22px]" />
        </span>
        <span class="leading-tight">
          <span class="block font-serif text-[17px] font-bold tracking-tight text-ink">拾页</span>
          <span class="block text-[10px] tracking-[0.2em] text-ink-faint">智能图书馆</span>
        </span>
      </RouterLink>
      <button
        type="button"
        class="flex h-8 w-8 items-center justify-center rounded-lg text-ink-faint transition duration-150 hover:bg-paper-card/70 hover:text-ink"
        :aria-label="isDark ? '切换到浅色模式' : '切换到深色模式'"
        :title="isDark ? '切换到浅色模式' : '切换到深色模式'"
        @click="toggleTheme"
      >
        <Sun v-if="isDark" class="h-4 w-4" />
        <Moon v-else class="h-4 w-4" />
      </button>
    </div>

    <nav class="flex flex-col gap-1">
      <RouterLink
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        :aria-current="isActive(item) ? 'page' : undefined"
        class="group relative flex items-center gap-2.5 rounded-xl py-2.5 pl-4 pr-3 text-[13.5px] font-medium transition duration-150 ease-smooth"
        :class="isActive(item) ? 'bg-paper-card text-brand-800 shadow-sm ring-1 ring-ink/5' : 'text-ink-soft hover:bg-paper-card/60 hover:text-ink'"
      >
        <span
          v-if="isActive(item)"
          class="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-700"
        />
        <component
          :is="item.icon"
          class="h-[18px] w-[18px]"
          :class="isActive(item) ? 'text-brand-700' : 'text-ink-faint group-hover:text-ink-soft'"
        />
        <span>{{ item.label }}</span>
        <span
          v-if="item.showCount && store.shelfCount"
          class="ml-auto rounded-full bg-amber-100 px-1.5 py-0.5 text-[10.5px] font-bold leading-none text-amber-600 tabular-nums"
          :class="{ 'animate-badge-pop': badgePulse }"
        >
          {{ store.shelfCount }}
        </span>
      </RouterLink>
    </nav>

    <!-- 答辩演示入口：低干扰分组，不占普通读者主导航 -->
    <div class="mt-4 border-t border-ink/10 pt-3">
      <p class="px-2 pb-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-ghost">答辩演示</p>
      <RouterLink
        v-for="item in demoItems"
        :key="item.to"
        :to="item.to"
        :aria-current="isActive(item) ? 'page' : undefined"
        class="group relative flex items-center gap-2.5 rounded-xl py-2 pl-4 pr-3 text-[12.5px] font-medium transition duration-150 ease-smooth"
        :class="isActive(item) ? 'bg-paper-card text-brand-800 shadow-sm ring-1 ring-ink/5' : 'text-ink-faint hover:bg-paper-card/60 hover:text-ink'"
      >
        <span
          v-if="isActive(item)"
          class="absolute left-0 top-1/2 h-4 w-[3px] -translate-y-1/2 rounded-r-full bg-brand-700"
        />
        <component :is="item.icon" class="h-4 w-4" :class="isActive(item) ? 'text-brand-700' : 'text-ink-faint group-hover:text-ink-soft'" />
        <span>{{ item.label }}</span>
        <span class="ml-auto rounded-full bg-ink/5 px-1.5 py-0.5 text-[9.5px] font-medium text-ink-faint">演示</span>
      </RouterLink>
    </div>

    <div class="flex-1" />

    <!-- 翻页音效开关：默认关闭，开启后抽书 / 翻页时播放合成的纸页声 -->
    <div class="mb-2 flex items-center justify-between rounded-xl px-2 py-1">
      <span class="inline-flex items-center gap-1.5 text-caption text-ink-faint">
        <Volume2 v-if="soundOn" class="h-3.5 w-3.5 text-brand-600" />
        <VolumeX v-else class="h-3.5 w-3.5" />
        翻页音效
      </span>
      <button
        type="button"
        role="switch"
        :aria-checked="soundOn"
        aria-label="翻页音效"
        class="relative h-5 w-9 rounded-full transition-colors duration-150"
        :class="soundOn ? 'bg-brand-600' : 'bg-ink/20'"
        @click="toggleSound"
      >
        <span
          class="absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all duration-200 ease-smooth"
          :class="soundOn ? 'left-[18px]' : 'left-0.5'"
        />
      </button>
    </div>

    <!-- 底部：当前用户 + 切换账号 -->
    <div ref="accountWrapRef" class="relative border-t border-ink/10 pt-3">
      <button
        type="button"
        class="group flex w-full items-center gap-2.5 rounded-xl px-2 py-2 text-left transition duration-150 ease-smooth hover:bg-paper-card/70"
        :aria-expanded="accountOpen"
        aria-label="切换账号"
        @click="accountOpen = !accountOpen"
      >
        <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white" :class="avatarClass">
          {{ avatarChar }}
        </span>
        <span class="min-w-0 flex-1">
          <span class="block truncate text-[13px] font-semibold text-ink">{{ me?.username || '读者' }}</span>
          <span class="block truncate text-caption text-ink-faint">{{ personaLine }}</span>
        </span>
        <ChevronUp class="h-4 w-4 shrink-0 text-ink-faint transition-transform duration-150 group-hover:text-ink-soft" :class="{ 'rotate-180': accountOpen }" />
      </button>

      <div v-if="accountOpen" class="card absolute bottom-full left-0 z-50 mb-2 w-[236px] animate-pop-in p-2 shadow-lift">
        <p class="px-2 pb-1 pt-1 text-micro font-semibold tracking-wider text-ink-faint">切换账号</p>
        <div class="max-h-[220px] space-y-0.5 overflow-y-auto scrollbar-thin">
          <button
            v-for="u in store.users"
            :key="u.id"
            type="button"
            class="flex w-full items-start gap-2.5 rounded-xl px-2 py-2 text-left transition-colors duration-150"
            :class="u.id === store.currentUserId ? 'bg-brand-50' : 'hover:bg-ink/5'"
            :disabled="switching"
            @click="onSwitch(u)"
          >
            <span class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-bold text-white" :class="avatarPalette[(u.id - 1) % avatarPalette.length]">
              {{ u.username.slice(0, 1) }}
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate text-[13px] font-semibold text-ink">{{ u.username }}</span>
              <span class="mt-0.5 block text-caption leading-snug text-ink-faint line-clamp-2">
                {{ cleanPersona(u.persona) || '爱读书的读者' }}
              </span>
            </span>
            <Check v-if="u.id === store.currentUserId" class="mt-1 h-4 w-4 shrink-0 text-brand-700" />
          </button>
        </div>

        <div class="my-2 h-px bg-ink/5" />

        <div class="px-1.5 pb-1">
          <p class="mb-1.5 text-micro font-semibold tracking-wider text-ink-faint">新建账号</p>
          <input
            v-model="form.username"
            class="input !py-1.5 text-[12.5px]"
            placeholder="输入昵称，如：小明"
            aria-label="新昵称"
            maxlength="32"
            @keydown.enter.prevent="onCreate"
          />
          <input
            v-model="form.persona"
            class="input mt-1.5 !py-1.5 text-[12.5px]"
            placeholder="一句话喜好（可选）"
            aria-label="一句话喜好"
            maxlength="120"
            @keydown.enter.prevent="onCreate"
          />
          <button type="button" class="btn-primary mt-2 w-full !py-1.5 text-[12.5px]" :disabled="creating" @click="onCreate">
            <Loader2 v-if="creating" class="h-3.5 w-3.5 animate-spin" />
            <Plus v-else class="h-3.5 w-3.5" />
            {{ creating ? '创建中…' : '创建并切换' }}
          </button>
        </div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.22s ease;
}
.drawer-enter-active .drawer-panel,
.drawer-leave-active .drawer-panel {
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}
.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
.drawer-enter-from .drawer-panel,
.drawer-leave-to .drawer-panel {
  transform: translateX(-100%);
}
</style>
