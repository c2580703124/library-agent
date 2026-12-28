<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import {
  Sparkles,
  Send,
  Plus,
  ShieldCheck,
  ShieldOff,
  ChevronDown,
  CheckCircle2,
  Loader2,
  Wrench,
  Search as SearchIcon,
  BookOpenText,
  HelpCircle,
  BookmarkPlus,
  History,
  Info,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, currentUser, notifyShelfChanged, showToast } from '@/store/app'
import BookCard from '@/components/BookCard.vue'

const me = computed(() => currentUser())

const sessionId = ref('')
const messages = ref([])
const loadingHistory = ref(false)
const sending = ref(false)
const input = ref('')
const listRef = ref(null)
const error = ref('')
const useProfile = ref(localStorage.getItem('library-agent.useProfile') !== 'false')
let localSeq = -1

const quickAsks = [
  '最近想看点有意思的书',
  '推荐两本高口碑推理小说',
  '把第二本加到我的书架',
  '推荐适合我的书',
]

const tools = [
  { icon: SearchIcon, name: 'search_books', desc: '语义 + 关键词混合检索馆藏（5 星制 / 26 类目）' },
  { icon: BookOpenText, name: 'get_book_detail', desc: '读完整简介与高赞读者短评，核验真实口碑' },
  { icon: HelpCircle, name: 'ask_user', desc: '需求模糊时先给出 2~4 个可点击方向，不盲搜' },
  { icon: BookmarkPlus, name: 'add_to_shelf', desc: '“把第 N 本加到书架”精准映射并写入书架' },
]

const likedTags = computed(() =>
  (me.value?.liked_tags || '')
    .split('|')
    .map((s) => s.trim())
    .filter(Boolean),
)

// 上一轮已展示的推荐编号映射：从会话中最近一条带 recommended_books 的 assistant 消息提取
const lastRecommended = computed(() => {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    const m = messages.value[i]
    const recs = m.metadata?.recommended_books
    if (m.role === 'assistant' && Array.isArray(recs) && recs.length) {
      return recs.map((r) => ({ index: r.index, id: r.id, title: r.title }))
    }
  }
  return []
})

function defaultSession(uid) {
  return `sess-user${uid}-default`
}

async function loadHistory() {
  if (!store.currentUserId) return
  loadingHistory.value = true
  error.value = ''
  try {
    const data = await api.getChatHistory(store.currentUserId, sessionId.value)
    messages.value = data.messages || []
  } catch (err) {
    error.value = err?.message || '对话历史加载失败'
    messages.value = []
  } finally {
    loadingHistory.value = false
    scrollToBottom()
  }
}

function initSession() {
  sessionId.value = defaultSession(store.currentUserId)
  messages.value = []
  loadHistory()
}

function scrollToBottom() {
  nextTick(() => {
    const el = listRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

function toggleProfile() {
  useProfile.value = !useProfile.value
  localStorage.setItem('library-agent.useProfile', String(useProfile.value))
  showToast(useProfile.value ? '已开启：推荐会参考你的书架与搜索历史' : '已关闭：推荐不再参考个人画像', 'info')
}

function newSession() {
  if (sending.value) return
  sessionId.value = `sess-user${store.currentUserId}-${Date.now().toString(36)}`
  messages.value = []
  input.value = ''
  showToast('已开启新对话', 'info')
}

async function send(text) {
  const content = (typeof text === 'string' ? text : input.value).trim()
  if (!content || sending.value) return
  if (content.length > 2000) {
    showToast('消息最长 2000 字', 'error')
    return
  }
  const uid = store.currentUserId
  const sid = sessionId.value
  const historyPayload = messages.value
    .filter((m) => m.role === 'user' || m.role === 'assistant')
    .slice(-12)
    .map((m) => ({ role: m.role, content: m.content }))
  const mapping = lastRecommended.value

  input.value = ''
  const optimistic = { id: localSeq--, role: 'user', content, metadata: {}, created_at: '', pending: true }
  messages.value.push(optimistic)
  sending.value = true
  scrollToBottom()

  try {
    const res = await api.sendChat({
      user_id: uid,
      session_id: sid,
      message: content,
      use_profile: useProfile.value,
      history: historyPayload,
      last_recommended_books: mapping.length ? mapping : null,
    })

    // 以服务端持久化的会话历史为准（拿到真实消息 id 与时间）
    let replaced = false
    try {
      const hist = await api.getChatHistory(uid, sid)
      if (hist.messages?.length) {
        messages.value = hist.messages
        replaced = true
      }
    } catch {
      /* 历史接口异常时用本地拼装兜底 */
    }
    if (!replaced) {
      messages.value = messages.value.filter((m) => m !== optimistic)
      messages.value.push({ id: localSeq--, role: 'user', content, metadata: {}, created_at: '' })
      messages.value.push({
        id: localSeq--,
        role: 'assistant',
        content: res.reply,
        metadata: {
          ask_user: res.ask_user,
          recommended_books: res.recommended_books || [],
          shelf_updated: res.shelf_updated || [],
          tool_trace: res.tool_trace || [],
          used_profile: res.used_profile,
        },
        created_at: '',
      })
    }

    if (res.shelf_updated?.length) {
      await notifyShelfChanged()
      const first = res.shelf_updated[0]
      showToast(
        first.action === 'added' ? `已把《${first.title}》加入书架，角标已同步` : `《${first.title}》已在书架中`,
        'success',
      )
    }
  } catch (err) {
    messages.value = messages.value.filter((m) => m !== optimistic)
    messages.value.push({ id: localSeq--, role: 'user', content, metadata: {}, created_at: '' })
    messages.value.push({
      id: localSeq--,
      role: 'assistant',
      content: `抱歉，AI 导读服务暂时不可用：${err?.message || '请稍后再试'}。你可以稍后重试，或先到首页与搜索页逛逛。`,
      metadata: { error: true },
      created_at: '',
    })
    showToast(err?.message || '发送失败', 'error')
  } finally {
    sending.value = false
    scrollToBottom()
  }
}

function onEnter(e) {
  // Shift+Enter 换行，Enter 发送；输入法组合态不触发
  if (e.isComposing) return
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

onMounted(() => {
  initSession()
})

watch(
  () => store.currentUserId,
  (uid, old) => {
    if (!uid || !old) return
    initSession()
  },
)

// 新消息 / 发送态变化时滚到底部
watch(
  () => [messages.value.length, sending.value],
  () => scrollToBottom(),
)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <!-- 标题 -->
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <p class="eyebrow">DeepSeek 原生 Tool Calling · 隐私可控</p>
        <h1 class="mt-1 font-serif text-2xl font-bold tracking-tight text-ink sm:text-3xl">AI 导读舱</h1>
        <p class="mt-2 max-w-2xl text-[13px] leading-relaxed text-ink-soft">
          需求模糊时先追问方向；推荐前会读真实读者短评核验口碑；说一句“把第二本加到书架”，它就把编号映射到真实
          <code class="rounded bg-ink/5 px-1">book_id</code> 并写入你的书架。
        </p>
      </div>
      <div class="flex items-center gap-2">
        <RouterLink to="/shelf" class="btn-ghost">查看书架（{{ store.shelfCount }}）</RouterLink>
        <button type="button" class="btn-primary" :disabled="sending" @click="newSession">
          <Plus class="h-4 w-4" /> 新开对话
        </button>
      </div>
    </div>

    <div class="mt-5 grid gap-5 lg:grid-cols-[minmax(0,1fr)_292px]">
      <!-- 对话主面板 -->
      <section class="card flex h-[74vh] min-h-[540px] flex-col overflow-hidden lg:h-[calc(100vh-210px)] lg:max-h-[840px]">
        <!-- 顶部：隐私开关 -->
        <div class="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-ink/5 bg-paper/60 px-4 py-3">
          <div class="flex items-center gap-2.5">
            <button
              type="button"
              role="switch"
              :aria-checked="useProfile"
              aria-label="是否参考个人书架与搜索历史"
              class="relative h-6 w-11 shrink-0 rounded-full transition-colors"
              :class="useProfile ? 'bg-brand-600' : 'bg-ink/20'"
              @click="toggleProfile"
            >
              <span
                class="absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all duration-200"
                :class="useProfile ? 'left-[22px]' : 'left-0.5'"
              />
            </button>
            <div class="leading-tight">
              <p class="flex items-center gap-1.5 text-[13px] font-semibold text-ink">
                <ShieldCheck v-if="useProfile" class="h-4 w-4 text-brand-600" />
                <ShieldOff v-else class="h-4 w-4 text-ink-faint" />
                参考我的书架与搜索历史
                <span class="rounded-full px-1.5 py-0.5 text-[10px] font-semibold" :class="useProfile ? 'bg-brand-50 text-brand-700' : 'bg-ink/5 text-ink-faint'">
                  use_profile = {{ useProfile }}
                </span>
              </p>
              <p class="mt-0.5 text-[11.5px] text-ink-faint">
                {{ useProfile ? '开启：画像会注入 System Prompt，优先推荐契合偏好但未收藏的新书。' : '关闭：不注入任何个人画像，仅按当前对话客观推荐。' }}
              </p>
            </div>
          </div>
          <span class="ml-auto hidden items-center gap-1 text-[11.5px] text-ink-faint sm:inline-flex">
            <Info class="h-3.5 w-3.5" /> 少于 4 轮响应 · 非流式 JSON
          </span>
        </div>

        <!-- 消息滚动区 -->
        <div ref="listRef" class="flex-1 space-y-4 overflow-y-auto scrollbar-thin bg-paper/30 px-4 py-4 sm:px-5">
          <!-- 历史加载 -->
          <div v-if="loadingHistory" class="flex items-center justify-center gap-2 py-16 text-[13px] text-ink-faint">
            <Loader2 class="h-4 w-4 animate-spin" /> 正在翻找历史对话…
          </div>

          <!-- 欢迎页 -->
          <div v-else-if="!messages.length" class="flex h-full flex-col items-center justify-center px-2 py-6 text-center">
            <span class="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-700 to-brand-500 text-white shadow-[0_10px_24px_-10px_rgba(31,101,87,0.8)]">
              <Sparkles class="h-7 w-7" />
            </span>
            <h2 class="mt-4 font-serif text-xl font-bold text-ink">你好，我是拾页 AI 导读员</h2>
            <p class="mt-2 max-w-md text-[13px] leading-relaxed text-ink-soft">
              告诉我你想读的方向或此刻的心情，我会先追问不明确的地方，再检索馆藏、读真实读者短评，
              最后把值得读的书递到你手上。
            </p>
            <div class="mt-5 grid w-full max-w-lg grid-cols-1 gap-2 sm:grid-cols-2">
              <button
                v-for="qa in quickAsks"
                :key="qa"
                type="button"
                class="rounded-2xl border border-ink/10 bg-white/80 px-3.5 py-2.5 text-left text-[13px] text-ink-soft transition hover:-translate-y-0.5 hover:border-brand-300 hover:text-brand-700 hover:shadow-card"
                @click="send(qa)"
              >
                {{ qa }}
              </button>
            </div>
          </div>

          <!-- 消息流 -->
          <template v-else>
            <div
              v-for="(msg, idx) in messages"
              :key="msg.id ?? `m-${idx}`"
              class="flex gap-2.5"
              :class="msg.role === 'user' ? 'justify-end' : 'items-start'"
            >
              <!-- 助手头像 -->
              <span
                v-if="msg.role === 'assistant'"
                class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white"
              >
                <Sparkles class="h-4 w-4" />
              </span>

              <!-- 用户气泡 -->
              <div
                v-if="msg.role === 'user'"
                class="max-w-[86%] whitespace-pre-line rounded-2xl rounded-br-md bg-brand-700 px-4 py-2.5 text-[13.5px] leading-relaxed text-white shadow-sm"
              >
                {{ msg.content }}
              </div>

              <!-- 助手消息块 -->
              <div v-else class="min-w-0 max-w-[92%] flex-1 space-y-2.5 sm:max-w-[88%]">
                <div
                  class="whitespace-pre-line rounded-2xl rounded-tl-md border border-ink/5 bg-white px-4 py-3 text-[13.5px] leading-[1.75] text-ink shadow-sm"
                >
                  {{ msg.content }}
                </div>

                <!-- ask_user 可点击选项卡片 -->
                <div
                  v-if="msg.metadata?.ask_user"
                  class="rounded-2xl border border-brand-100 bg-brand-50/70 p-3.5"
                >
                  <p class="flex items-start gap-1.5 text-[13px] font-medium text-brand-900">
                    <HelpCircle class="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                    {{ msg.metadata.ask_user.question }}
                  </p>
                  <div class="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <button
                      v-for="opt in msg.metadata.ask_user.options"
                      :key="opt"
                      type="button"
                      class="rounded-xl border border-brand-200 bg-white px-3 py-2 text-[13px] font-medium text-brand-800 transition enabled:hover:bg-brand-700 enabled:hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
                      :disabled="sending"
                      @click="send(opt)"
                    >
                      {{ opt }}
                    </button>
                  </div>
                  <p class="mt-2 text-[11.5px] text-brand-700/70">点击任一方向即可继续（也可以直接在下方输入别的想法）。</p>
                </div>

                <!-- 推荐书卡 #1 #2 #3 -->
                <div v-if="msg.metadata?.recommended_books?.length" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <BookCard
                    v-for="bk in msg.metadata.recommended_books"
                    :key="`${bk.id}-${bk.index}`"
                    :book="bk"
                    :badge-index="bk.index"
                  />
                </div>

                <!-- shelf_updated 绿色反馈条 -->
                <div
                  v-if="msg.metadata?.shelf_updated?.length"
                  class="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-[13px] text-emerald-800"
                >
                  <CheckCircle2 class="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <div class="min-w-0">
                    <p v-for="s in msg.metadata.shelf_updated" :key="`${s.book_id}-${s.action}`" class="font-medium">
                      <template v-if="s.action === 'added'">已将《{{ s.title }}》加入书架</template>
                      <template v-else>《{{ s.title }}》已在书架中，无需重复添加</template>
                      <span class="font-normal text-emerald-700/75">（book_id={{ s.book_id }}）</span>
                    </p>
                    <p class="mt-1 text-[11.5px] text-emerald-700/75">
                      右上角「我的书架」角标已同步 +1，书架页会显示「AI 助手添加」徽章。
                    </p>
                  </div>
                </div>

                <!-- tool_trace 可折叠思考轨迹 -->
                <details
                  v-if="msg.metadata?.tool_trace?.length"
                  class="group rounded-xl border border-ink/5 bg-paper/70 text-[12px]"
                >
                  <summary
                    class="flex cursor-pointer list-none select-none items-center gap-1.5 px-3 py-2 text-ink-faint transition-colors hover:text-ink-soft"
                  >
                    <ChevronDown class="h-3.5 w-3.5 shrink-0 transition-transform group-open:rotate-180" />
                    <Wrench class="h-3.5 w-3.5 shrink-0" />
                    <span>思考轨迹 · {{ msg.metadata.tool_trace.length }} 步</span>
                    <span class="ml-auto rounded-full bg-ink/5 px-1.5 py-0.5 text-[10.5px]">
                      {{ msg.metadata.used_profile ? '已参考画像' : '未参考画像' }}
                    </span>
                  </summary>
                  <ol class="space-y-2 border-t border-ink/5 px-3 py-2.5">
                    <li v-for="(step, si) in msg.metadata.tool_trace" :key="si" class="flex gap-2">
                      <span class="mt-0.5 flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-full bg-brand-100 text-[10px] font-bold text-brand-800">
                        {{ si + 1 }}
                      </span>
                      <div class="min-w-0 flex-1">
                        <p class="flex flex-wrap items-center gap-1.5">
                          <code class="rounded bg-brand-50 px-1.5 py-0.5 text-[11px] font-semibold text-brand-800">{{ step.tool }}</code>
                          <span class="text-ink-soft">{{ step.summary }}</span>
                        </p>
                        <code class="mt-0.5 block break-all text-[10.5px] leading-relaxed text-ink-faint">
                          args: {{ JSON.stringify(step.args || {}) }}
                        </code>
                      </div>
                    </li>
                  </ol>
                </details>
              </div>
            </div>

            <!-- 思考中 -->
            <div v-if="sending" class="flex items-start gap-2.5">
              <span class="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white">
                <Sparkles class="h-4 w-4 animate-pulse" />
              </span>
              <div class="flex items-center gap-2 rounded-2xl rounded-tl-md border border-ink/5 bg-white px-4 py-3 text-[13px] text-ink-soft shadow-sm">
                <span class="flex items-center gap-1">
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500" />
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500 [animation-delay:0.2s]" />
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500 [animation-delay:0.4s]" />
                </span>
                正在翻书、读短评、核验口碑…
              </div>
            </div>
          </template>
        </div>

        <!-- 底部：快捷提问 + 输入 -->
        <div class="border-t border-ink/5 bg-paper-card px-3.5 py-3 sm:px-4">
          <div class="mb-2.5 flex gap-1.5 overflow-x-auto pb-0.5 scrollbar-thin">
            <button
              v-for="qa in quickAsks"
              :key="qa"
              type="button"
              class="chip shrink-0 whitespace-nowrap hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
              :disabled="sending"
              @click="send(qa)"
            >
              {{ qa }}
            </button>
          </div>

          <form class="flex items-end gap-2" @submit.prevent="send()">
            <textarea
              v-model="input"
              rows="1"
              maxlength="2000"
              class="input max-h-32 min-h-[44px] flex-1 resize-none !py-2.5 leading-relaxed"
              placeholder="说说你想读什么，例如：想找两本反转震撼的推理小说…（Enter 发送，Shift+Enter 换行）"
              :disabled="sending"
              @keydown="onEnter"
            />
            <button
              type="submit"
              class="btn-primary h-[44px] shrink-0 !px-4"
              :disabled="sending || !input.trim()"
            >
              <Loader2 v-if="sending" class="h-4 w-4 animate-spin" />
              <Send v-else class="h-4 w-4" />
              <span class="hidden sm:inline">{{ sending ? '思考中' : '发送' }}</span>
            </button>
          </form>
          <p class="mt-2 text-[11px] leading-relaxed text-ink-faint">
            导读员只推荐馆藏内真实存在的书，评分统一为 5 星制；书目与短评来自 NeoDB API，AI 建议仅供参考。
          </p>
        </div>
      </section>

      <!-- 右侧信息栏 -->
      <aside class="hidden flex-col gap-4 lg:flex">
        <!-- 当前画像 -->
        <div class="card p-4">
          <h3 class="flex items-center gap-1.5 font-serif text-[15px] font-bold text-ink">
            <Sparkles class="h-4 w-4 text-brand-600" /> 本次对话画像
          </h3>
          <div class="mt-3 flex items-start gap-2.5">
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-700 text-[13px] font-bold text-white">
              {{ (me?.username || '读').slice(0, 1) }}
            </span>
            <div class="min-w-0">
              <p class="truncate text-[13.5px] font-semibold text-ink">{{ me?.username }}</p>
              <p class="mt-0.5 text-[11.5px] leading-relaxed text-ink-faint">
                {{ me?.persona || '自定义读者，暂无画像说明' }}
              </p>
            </div>
          </div>
          <div class="mt-3 space-y-2 rounded-xl bg-paper px-3 py-2.5 text-[12px]">
            <div class="flex items-center justify-between">
              <span class="text-ink-faint">书架藏书</span>
              <span class="font-semibold text-ink tabular-nums">{{ store.shelfCount }} 本</span>
            </div>
            <div v-if="likedTags.length" class="flex items-start justify-between gap-2">
              <span class="shrink-0 text-ink-faint">偏好标签</span>
              <span class="flex flex-wrap justify-end gap-1">
                <span v-for="t in likedTags" :key="t" class="rounded bg-white px-1.5 py-0.5 text-[11px] text-ink-soft">{{ t }}</span>
              </span>
            </div>
            <div class="flex items-center justify-between">
              <span class="text-ink-faint">画像注入</span>
              <span class="font-semibold" :class="useProfile ? 'text-brand-700' : 'text-ink-faint'">{{ useProfile ? '已开启' : '已关闭' }}</span>
            </div>
          </div>
          <p class="mt-2.5 text-[11.5px] leading-relaxed text-ink-faint">
            开关状态只影响本次会话下发给模型的 System Prompt；关闭后仍可正常荐书与加书架。
          </p>
        </div>

        <!-- 上一轮编号映射 -->
        <div class="card p-4">
          <h3 class="flex items-center gap-1.5 font-serif text-[15px] font-bold text-ink">
            <History class="h-4 w-4 text-amber-500" /> 上一轮推荐编号映射
          </h3>
          <ul v-if="lastRecommended.length" class="mt-2.5 space-y-1.5 text-[12.5px]">
            <li v-for="r in lastRecommended" :key="r.index" class="flex items-center gap-2 rounded-lg bg-paper px-2.5 py-1.5">
              <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-700 text-[10.5px] font-bold text-white">#{{ r.index }}</span>
              <span class="min-w-0 flex-1 truncate text-ink-soft">《{{ r.title }}》</span>
              <code class="shrink-0 text-[11px] text-ink-faint">id={{ r.id }}</code>
            </li>
          </ul>
          <p v-else class="mt-2.5 rounded-xl border border-dashed border-ink/10 px-3 py-3 text-[12px] leading-relaxed text-ink-faint">
            推荐出书单后，这里会列出“第 N 本 → book_id”的映射，正是“把第二本加到书架”能精准命中的依据。
          </p>
        </div>

        <!-- 四个工具 -->
        <div class="card p-4">
          <h3 class="flex items-center gap-1.5 font-serif text-[15px] font-bold text-ink">
            <Wrench class="h-4 w-4 text-brand-600" /> 导读员能做什么
          </h3>
          <ul class="mt-3 space-y-3">
            <li v-for="t in tools" :key="t.name" class="flex items-start gap-2.5">
              <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700">
                <component :is="t.icon" class="h-3.5 w-3.5" />
              </span>
              <div class="min-w-0">
                <code class="text-[12px] font-semibold text-ink">{{ t.name }}</code>
                <p class="mt-0.5 text-[11.5px] leading-relaxed text-ink-faint">{{ t.desc }}</p>
              </div>
            </li>
          </ul>
          <div class="mt-3 flex items-center justify-between border-t border-ink/5 pt-2.5 text-[11.5px] text-ink-faint">
            <span class="truncate">会话：<code>{{ sessionId || '—' }}</code></span>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>
