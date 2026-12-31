<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, toRefs, watch } from 'vue'
import {
  Sparkles,
  Send,
  Plus,
  ShieldCheck,
  ShieldOff,
  CheckCircle2,
  Loader2,
  HelpCircle,
  ArrowRight,
  ListTree,
} from 'lucide-vue-next'
import * as api from '@/api/client'
import { store, notifyShelfChanged, showToast } from '@/store/app'
import { friendlyError } from '@/utils/format'
import BookCard from '@/components/BookCard.vue'
import ToolTrace from '@/components/ToolTrace.vue'
import AssistantText from '@/components/AssistantText.vue'

// 对话跟随当前登录的读者，切换路由时保留未完成的请求和输入草稿。
// 退出登录时由 clearReader 释放，不将聊天内容写入浏览器存储。
if (store.chat?.uid !== store.currentUserId) {
  store.chat = {
    uid: store.currentUserId,
    sessionId: '',
    messages: [],
    loadingHistory: false,
    historyError: false,
    sending: false,
    input: '',
    localSeq: -1,
    scrollTop: null,
  }
}
const chat = store.chat
const { sessionId, messages, loadingHistory, historyError, sending, input } = toRefs(chat)
const isCurrent = () => store.chat === chat && store.currentUserId === chat.uid
const listRef = ref(null)
const useProfile = ref(localStorage.getItem('library-agent.useProfile') !== 'false')
// 答辩演示开关：默认关闭以保持读者视角，打开后每条回答下方可展开 tool_trace
const showTrace = ref(localStorage.getItem('library-agent.showTrace') === 'true')

// 最后一条助手回答的下标：展开思考过程时默认展开它
const lastAssistantIndex = computed(() => {
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].role === 'assistant') return i
  }
  return -1
})

// 空对话态：2×2 示例卡（带一句“这句能干嘛”的说明）
const exampleCards = [
  { q: '最近想看点有意思的书', hint: '不知道读什么？先让我帮你找找方向' },
  { q: '推荐两本高口碑推理小说', hint: '直接告诉我想要什么类型、要几本' },
  { q: '推荐适合我的书', hint: '结合你的书架与最近搜索来挑' },
  { q: '想读点温暖治愈的散文随笔', hint: '也可以直接说类目、作者或此刻的心情' },
]

// 对话开始后折叠为一行快捷 chips
const quickAsks = ['最近想看点有意思的书', '推荐两本高口碑推理小说', '把第二本加到我的书架', '推荐适合我的书']

// 上一轮已展示的推荐：用于“把第二本加到书架”的编号映射（不展示给用户）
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

async function loadHistory() {
  if (!isCurrent() || loadingHistory.value) return
  loadingHistory.value = true
  historyError.value = false
  try {
    // 省略 session_id，由后端返回当前读者最后使用的会话，新读者得到默认会话。
    const data = await api.getChatHistory(chat.uid)
    if (!isCurrent()) return
    if (!data.session_id || !Array.isArray(data.messages)) throw new Error('无效的对话记录')
    sessionId.value = data.session_id
    messages.value = data.messages
  } catch {
    historyError.value = true
  } finally {
    loadingHistory.value = false
    scrollToBottom()
  }
}

function scrollToBottom() {
  nextTick(() => {
    const el = listRef.value
    if (!el) return
    // 空对话回到欢迎页顶部；有消息时滚到最新一条
    el.scrollTop = messages.value.length ? el.scrollHeight : 0
  })
}

function toggleProfile() {
  useProfile.value = !useProfile.value
  localStorage.setItem('library-agent.useProfile', String(useProfile.value))
  showToast(useProfile.value ? '已开启：推荐会结合你的书架与最近搜索' : '已关闭：只根据这次对话来推荐', 'info')
}

function toggleTrace() {
  showTrace.value = !showTrace.value
  localStorage.setItem('library-agent.showTrace', String(showTrace.value))
  showToast(showTrace.value ? '已开启「查看思考过程」：回答下方可展开工具调用轨迹' : '已关闭「查看思考过程」', 'info')
}

function newSession() {
  if (sending.value || loadingHistory.value) return
  historyError.value = false
  sessionId.value = `sess-user${store.currentUserId}-${Date.now().toString(36)}`
  messages.value = []
  input.value = ''
  scrollToBottom()
  showToast('已开启新对话', 'info')
}

async function send(text) {
  const content = (typeof text === 'string' ? text : input.value).trim()
  if (!content || sending.value || !sessionId.value || !isCurrent()) return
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
  const optimistic = { id: chat.localSeq--, role: 'user', content, metadata: {}, created_at: '', pending: true }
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

    if (!isCurrent()) return
    // 以服务端持久化的会话历史为准（拿到真实消息 id 与时间）
    let replaced = false
    try {
      const hist = await api.getChatHistory(uid, sid)
      if (!isCurrent()) return
      if (hist.messages?.length) {
        messages.value = hist.messages
        replaced = true
      }
    } catch {
      /* 历史接口异常时用本地拼装兜底 */
    }
    if (!isCurrent()) return
    if (!replaced) {
      messages.value = messages.value.filter((m) => m.id !== optimistic.id)
      messages.value.push({ id: chat.localSeq--, role: 'user', content, metadata: {}, created_at: '' })
      messages.value.push({
        id: chat.localSeq--,
        role: 'assistant',
        content: res.reply,
        metadata: {
          ask_user: res.ask_user,
          recommended_books: res.recommended_books || [],
          shelf_updated: res.shelf_updated || [],
          used_profile: res.used_profile,
        },
        created_at: '',
      })
    }

    if (res.shelf_updated?.length) {
      await notifyShelfChanged()
      if (!isCurrent()) return
      const first = res.shelf_updated[0]
      showToast(first.action === 'added' ? `已把《${first.title}》加入书架` : `《${first.title}》已在书架中`, 'success')
    }
  } catch (err) {
    if (!isCurrent()) return
    messages.value = messages.value.filter((m) => m.id !== optimistic.id)
    messages.value.push({ id: chat.localSeq--, role: 'user', content, metadata: {}, created_at: '' })
    messages.value.push({
      id: chat.localSeq--,
      role: 'assistant',
      content: `抱歉，我这边暂时没能回答：${friendlyError(err, '发送消息', '请再发一次试试')}`,
      metadata: { error: true },
      created_at: '',
    })
    showToast(friendlyError(err, '发送消息', '请再发一次试试'), 'error')
  } finally {
    sending.value = false
    chat.scrollTop = null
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
  if (!sessionId.value && !loadingHistory.value) {
    loadHistory()
  } else if (chat.scrollTop != null && listRef.value) {
    listRef.value.scrollTop = chat.scrollTop
  } else {
    scrollToBottom()
  }
})

onBeforeUnmount(() => {
  chat.scrollTop = loadingHistory.value || sending.value ? null : listRef.value?.scrollTop
})

watch(
  () => [messages.value.length, sending.value],
  () => scrollToBottom(),
)
</script>

<template>
  <div class="page-shell py-6 sm:py-8">
    <div class="mx-auto flex w-full max-w-3xl flex-col">
      <!-- 标题 -->
      <div class="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p class="eyebrow">拾页 · 阅读助手</p>
          <h1 class="page-title">AI 导读</h1>
          <p class="mt-2 max-w-xl text-sub leading-relaxed text-ink-soft">
            不知道读什么、想找某类书，或者想让我推荐几本——告诉我你的想法就好。
          </p>
        </div>
        <button type="button" class="btn-primary h-9 !px-4 text-[13px]" :disabled="sending || loadingHistory" @click="newSession">
          <Plus class="h-4 w-4" /> 开启新对话
        </button>
      </div>

      <!-- 对话区（直铺式：不再让每条回答都包一层气泡） -->
      <section class="mt-4 flex h-[74vh] min-h-[560px] flex-col lg:h-[calc(100vh-220px)] lg:max-h-[840px]">
        <!-- 顶部：是否参考书架与搜索记录 + 答辩用「查看思考过程」开关 -->
        <div class="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-2xl bg-paper-soft px-4 py-2.5 ring-1 ring-ink/5">
          <button
            type="button"
            role="switch"
            :aria-checked="useProfile"
            aria-label="是否参考我的书架与搜索记录"
            class="relative h-6 w-11 shrink-0 rounded-full transition-colors duration-150"
            :class="useProfile ? 'bg-brand-600' : 'bg-ink/20'"
            @click="toggleProfile"
          >
            <span
              class="absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all duration-200 ease-smooth"
              :class="useProfile ? 'left-[22px]' : 'left-0.5'"
            />
          </button>
          <div class="min-w-0 flex-1 leading-tight">
            <p class="flex items-center gap-1.5 text-sub font-semibold text-ink">
              <ShieldCheck v-if="useProfile" class="h-4 w-4 text-brand-600" />
              <ShieldOff v-else class="h-4 w-4 text-ink-faint" />
              参考我的书架与搜索记录
            </p>
            <p class="mt-0.5 text-caption text-ink-faint">
              {{ useProfile ? '已开启：推荐会结合你收藏的书与最近的搜索。' : '已关闭：只根据你这次对话来推荐。' }}
            </p>
          </div>

          <button
            type="button"
            role="switch"
            :aria-checked="showTrace"
            aria-label="查看思考过程"
            title="答辩演示：显示每轮回答的工具调用轨迹"
            class="inline-flex h-8 w-full shrink-0 items-center justify-center gap-1.5 rounded-full border px-3 text-caption font-medium transition duration-150 ease-smooth sm:w-auto"
            :class="showTrace ? 'border-brand-300 bg-brand-50 text-brand-800' : 'border-ink/10 bg-paper-card text-ink-faint hover:border-brand-200 hover:text-brand-700'"
            @click="toggleTrace"
          >
            <ListTree class="h-3.5 w-3.5" />
            查看思考过程
            <span
              class="ml-0.5 h-1.5 w-1.5 rounded-full transition-colors duration-150"
              :class="showTrace ? 'bg-brand-600' : 'bg-ink-ghost'"
            />
          </button>
        </div>

        <!-- 消息滚动区 -->
        <div ref="listRef" class="flex-1 overflow-y-auto px-0.5 py-4 scrollbar-thin sm:px-1">
          <div v-if="loadingHistory" class="flex items-center justify-center gap-2 py-16 text-sub text-ink-faint">
            <Loader2 class="h-4 w-4 animate-spin" /> 正在翻找聊天记录…
          </div>

          <div v-else-if="historyError" role="alert" class="py-16 text-center text-sm text-ink-soft">
            <p>暂时没能加载之前的对话，请稍后重试。</p>
            <button class="btn-primary mt-4" type="button" @click="loadHistory">重新加载</button>
          </div>

          <!-- 欢迎页：大号衬线问候 + 2×2 示例卡 -->
          <div v-else-if="!messages.length" class="flex h-full flex-col items-center justify-center px-1 py-4 text-center">
            <span
              class="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-700 text-white shadow-[0_10px_24px_-10px_rgba(31,101,87,0.8)]"
            >
              <Sparkles class="h-6 w-6" />
            </span>
            <h2 class="mt-4 font-serif text-[26px] font-bold tracking-tight text-ink sm:text-[30px]">
              你好，我是拾页 AI 导读员
            </h2>
            <p class="mt-2 max-w-md text-sub leading-relaxed text-ink-soft">
              告诉我你想读的方向或此刻的心情。如果我还不清楚你的偏好，会先问一句；也会翻翻真实读者的短评，再把值得读的书递给你。
            </p>
            <div class="mt-6 grid w-full max-w-xl grid-cols-1 gap-2.5 sm:grid-cols-2">
              <button
                v-for="ex in exampleCards"
                :key="ex.q"
                type="button"
                class="group flex flex-col items-start gap-1 rounded-2xl border border-ink/10 bg-paper-card px-4 py-3 text-left transition duration-150 ease-smooth enabled:hover:-translate-y-0.5 enabled:hover:border-brand-300 enabled:hover:shadow-card disabled:opacity-50"
                :disabled="sending"
                @click="send(ex.q)"
              >
                <span class="flex w-full items-center justify-between gap-2 text-sub font-medium text-ink transition-colors group-hover:text-brand-700">
                  <span>{{ ex.q }}</span>
                  <ArrowRight class="h-3.5 w-3.5 shrink-0 text-ink-ghost transition duration-150 group-hover:translate-x-0.5 group-hover:text-brand-600" />
                </span>
                <span class="text-caption leading-snug text-ink-faint">{{ ex.hint }}</span>
              </button>
            </div>
          </div>

          <!-- 消息流 -->
          <template v-else>
            <div
              v-for="(msg, idx) in messages"
              :key="msg.id ?? `m-${idx}`"
              class="mb-6 last:mb-2"
              :class="msg.role === 'user' ? 'flex justify-end' : 'flex items-start gap-3'"
            >
              <!-- 助手头像（用户消息不配头像） -->
              <span
                v-if="msg.role === 'assistant'"
                class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-700 text-white"
              >
                <Sparkles class="h-3.5 w-3.5" />
              </span>

              <!-- 用户消息：浅色药丸，右对齐 -->
              <div
                v-if="msg.role === 'user'"
                class="max-w-[78%] whitespace-pre-line rounded-2xl rounded-br-md bg-brand-50 px-4 py-2.5 text-[13.5px] leading-relaxed text-brand-900 ring-1 ring-brand-100"
              >
                {{ msg.content }}
              </div>

              <!-- 助手回答：直铺在对话区，内部模块依次排列 -->
              <div v-else class="min-w-0 flex-1 space-y-3">
                <AssistantText :text="msg.content" class="block text-[14px] leading-[1.8] text-ink" />

                <!-- 可点击的方向选项（2×2 卡片） -->
                <div v-if="msg.metadata?.ask_user" class="rounded-2xl border border-brand-100 bg-brand-50/60 p-3.5">
                  <p class="flex items-start gap-1.5 text-sub font-medium text-brand-900">
                    <HelpCircle class="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                    <AssistantText :text="msg.metadata.ask_user.question" />
                  </p>
                  <div class="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    <button
                      v-for="opt in msg.metadata.ask_user.options"
                      :key="opt"
                      type="button"
                      class="group flex items-center justify-between gap-2 rounded-xl border border-ink/10 bg-paper-card px-3.5 py-2.5 text-left text-sub font-medium text-ink transition duration-150 ease-smooth enabled:hover:-translate-y-0.5 enabled:hover:border-brand-400 enabled:hover:text-brand-800 enabled:hover:shadow-card disabled:cursor-not-allowed disabled:opacity-50"
                      :disabled="sending"
                      @click="send(opt)"
                    >
                      <span>{{ opt }}</span>
                      <ArrowRight class="h-3.5 w-3.5 shrink-0 text-ink-ghost transition duration-150 group-hover:translate-x-0.5 group-hover:text-brand-600" />
                    </button>
                  </div>
                  <p class="mt-2 text-caption text-ink-faint">点击任一方向即可继续，也可以直接在下方输入别的想法。</p>
                </div>

                <!-- 推荐书卡（带 #1 #2 编号） -->
                <div v-if="msg.metadata?.recommended_books?.length" class="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <BookCard
                    v-for="bk in msg.metadata.recommended_books"
                    :key="`${bk.id}-${bk.index}`"
                    :book="bk"
                    :badge-index="bk.index"
                  />
                </div>

                <!-- 加书架成功提示 -->
                <div
                  v-if="msg.metadata?.shelf_updated?.length"
                  class="flex items-start gap-2 rounded-xl border border-success-200 bg-success-50 px-3.5 py-2.5 text-sub text-success-800"
                >
                  <CheckCircle2 class="mt-0.5 h-4 w-4 shrink-0 text-success-600" />
                  <div class="min-w-0">
                    <p v-for="s in msg.metadata.shelf_updated" :key="`${s.book_id}-${s.action}`" class="font-medium">
                      <template v-if="s.action === 'added'">已将《{{ s.title }}》加入你的书架</template>
                      <template v-else>《{{ s.title }}》已经在你书架里了</template>
                    </p>
                    <RouterLink
                      v-if="msg.metadata.shelf_updated.some((s) => s.action === 'added')"
                      to="/shelf"
                      class="mt-1 inline-block text-caption text-success-700 underline underline-offset-2 hover:text-success-800"
                    >
                      去书架看看
                    </RouterLink>
                  </div>
                </div>

                <!-- 答辩演示：可折叠的思考过程（tool_trace） -->
                <ToolTrace
                  v-if="showTrace && msg.metadata?.tool_trace?.length"
                  :trace="msg.metadata.tool_trace"
                  :used-profile="msg.metadata.used_profile"
                  :default-open="idx === lastAssistantIndex"
                />
              </div>
            </div>

            <!-- 思考中：直铺一行，不套气泡 -->
            <div v-if="sending" class="flex items-start gap-3">
              <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-700 text-white">
                <Sparkles class="h-3.5 w-3.5 animate-pulse" />
              </span>
              <div class="flex items-center gap-2 py-1.5 text-sub text-ink-faint">
                <span class="flex items-center gap-1">
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500" />
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500 [animation-delay:0.2s]" />
                  <span class="h-1.5 w-1.5 animate-blink rounded-full bg-brand-500 [animation-delay:0.4s]" />
                </span>
                正在帮你翻书、查口碑…
              </div>
            </div>
          </template>
        </div>

        <!-- 底部：快捷提问（仅对话开始后）+ 药丸输入框 -->
        <div class="shrink-0 pt-2">
          <div v-if="messages.length" class="mb-2 flex gap-1.5 overflow-x-auto pb-1 scrollbar-thin">
            <button
              v-for="qa in quickAsks"
              :key="qa"
              type="button"
              class="chip h-8 shrink-0 whitespace-nowrap hover:border-brand-300 hover:text-brand-700 disabled:opacity-50"
              :disabled="sending"
              @click="send(qa)"
            >
              {{ qa }}
            </button>
          </div>

          <form
            class="flex items-end gap-2 rounded-[26px] border border-ink/10 bg-paper-card p-1.5 pl-4 shadow-card transition duration-200 ease-smooth focus-within:-translate-y-px focus-within:border-brand-400 focus-within:shadow-lift"
            @submit.prevent="send()"
          >
            <textarea
              v-model="input"
              rows="1"
              maxlength="2000"
              aria-label="输入你想读的书或问题"
              class="max-h-32 min-h-[40px] flex-1 resize-none border-0 bg-transparent py-2 text-[14px] leading-relaxed text-ink outline-none placeholder:text-ink-ghost"
              placeholder="说说你想读什么，例如：想找两本反转震撼的推理小说…"
              :disabled="sending || !sessionId"
              @keydown="onEnter"
            />
            <button
              type="submit"
              class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-700 text-white shadow-sm transition duration-150 ease-smooth hover:bg-brand-800 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"
              :disabled="sending || !sessionId || !input.trim()"
              :aria-label="sending ? '思考中' : '发送'"
            >
              <Loader2 v-if="sending" class="h-4 w-4 animate-spin" />
              <Send v-else class="h-4 w-4" />
            </button>
          </form>
          <p class="mt-2 text-center text-[11.5px] leading-relaxed text-ink-faint">
            AI 建议仅供参考，书目与短评来自 NeoDB；我只会推荐馆藏里真实存在的书。Enter 发送，Shift+Enter 换行
          </p>
        </div>
      </section>
    </div>
  </div>
</template>
