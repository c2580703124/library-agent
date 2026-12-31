<script setup>
import { computed, ref, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Check, Copy, Eye, EyeOff, KeyRound, Loader2, LockKeyhole, UserRound } from 'lucide-vue-next'
import BrandMark from '@/components/BrandMark.vue'
import { register, resetPassword } from '@/api/client'
import { signIn, notifySessionChange, store } from '@/store/app'

const router = useRouter()
const route = useRoute()
const login = computed(() => route.name === 'login')
const recovering = computed(() => route.name === 'forgot-password')
const username = ref('')
const password = ref('')
const confirm = ref('')
const recovery = ref('')
const issued = ref('')
const reveal = ref(false)
const copied = ref(false)
const busy = ref(false)
const error = ref('')
const heading = ref(null)
const link = name => ({ name, query: route.query.next ? { next: route.query.next } : {} })
const title = computed(() => issued.value ? (recovering.value ? '密码已重置' : '注册成功')
  : login.value ? '欢迎回来' : recovering.value ? '找回密码' : '创建账号')
const description = computed(() => issued.value ? '请妥善保存这份恢复码。它只显示一次，找回密码时需要用到。'
  : login.value ? '登录拾页，继续你的阅读。' : recovering.value ? '输入用户名和上次保存的恢复码，设置新密码。' : '注册拾页，拥有自己的书架和推荐书单。')

function clearFields() {
  password.value = confirm.value = recovery.value = error.value = ''
  reveal.value = copied.value = false
}
watch(() => route.name, () => {
  issued.value = ''
  clearFields()
  nextTick(() => heading.value?.focus())
})

async function submit() {
  if (busy.value) return
  error.value = ''
  if (!username.value.trim()) return error.value = '请输入用户名'
  if (recovering.value && !recovery.value.trim()) return error.value = '请输入恢复码'
  if (!password.value.trim() || password.value.length < 8) return error.value = '密码至少需要 8 位，不能全是空格'
  if (!login.value && password.value !== confirm.value) return error.value = '两次输入的密码不一致'
  const credentials = { username: username.value.trim(), password: password.value }
  busy.value = true
  try {
    store.error = ''
    if (login.value) {
      await signIn(credentials)
      const dest = router.getRoutes().find(r => !r.meta.auth && r.name && r.name === route.query.next)
      await router.replace({ name: dest?.name || 'home' })
    } else {
      const result = recovering.value
        ? await resetPassword({ ...credentials, recovery_code: recovery.value.trim() })
        : await register(credentials)
      if (recovering.value) notifySessionChange()
      issued.value = result.recovery_code
      clearFields()
      await nextTick()
      heading.value?.focus()
    }
  } catch (err) {
    error.value = err.status && err.status < 500 ? err.message : '暂时无法连接拾页，请稍后再试'
  } finally {
    busy.value = false
  }
}

async function copyCode() {
  try {
    await navigator.clipboard.writeText(issued.value)
    copied.value = true
    error.value = ''
  } catch {
    error.value = '请选中上方恢复码，手动复制保存'
  }
}
</script>

<template>
  <main class="reader-entry">
    <section class="binding" aria-labelledby="account-title">
      <div class="jacket">
        <div class="imprint">
          <span><BrandMark class="h-8 w-8" /></span>
          <b>拾页</b><i></i>智能图书馆
        </div>
      </div>
      <div class="paper">
        <div class="inside">
          <h1 id="account-title" ref="heading" tabindex="-1">{{ title }}</h1>
          <p class="intro">{{ description }}</p>
          <div v-if="issued" class="receipt">
            <strong>{{ recovering ? '新的恢复码' : '你的恢复码' }}</strong>
            <code>{{ issued }}</code>
            <button class="text-link inline-flex items-center gap-1.5" type="button" @click="copyCode">
              <Check v-if="copied" :size="16" /><Copy v-else :size="16" />{{ copied ? '已复制' : '复制恢复码' }}
            </button>
            <p v-if="error" role="alert">{{ error }}</p>
            <button class="enter" type="button" @click="router.replace(link('login'))">已保存，去登录 <ArrowRight :size="18" /></button>
          </div>
          <form v-else @submit.prevent="submit" :aria-busy="busy">
            <fieldset :disabled="busy">
              <label for="reader-name">用户名</label>
              <div class="entry-field">
                <UserRound /><input id="reader-name" v-model="username" name="username" autocomplete="username"
                  placeholder="请输入用户名" maxlength="32" required />
              </div>
              <template v-if="recovering">
                <label for="reader-code">恢复码</label>
                <div class="entry-field">
                  <KeyRound /><input id="reader-code" v-model="recovery" name="recovery" autocomplete="off"
                    placeholder="粘贴已保存的恢复码" maxlength="64" required />
                </div>
              </template>
              <div class="row">
                <label for="reader-password">{{ recovering ? '新密码' : '密码' }}</label>
                <RouterLink v-if="login && !busy" class="text-link" :to="link('forgot-password')">忘记密码？</RouterLink>
              </div>
              <div class="entry-field">
                <LockKeyhole /><input id="reader-password" v-model="password" name="password" :type="reveal ? 'text' : 'password'"
                  :autocomplete="login ? 'current-password' : 'new-password'" :placeholder="login ? '请输入密码' : '请设置 8 至 128 位密码'" maxlength="128" required />
                <button type="button" :aria-label="reveal ? '隐藏密码' : '显示密码'" :aria-pressed="reveal" @click="reveal = !reveal">
                  <EyeOff v-if="reveal" :size="18" /><Eye v-else :size="18" />
                </button>
              </div>
              <template v-if="!login">
                <label for="reader-confirm">{{ recovering ? '确认新密码' : '确认密码' }}</label>
                <div class="entry-field">
                  <LockKeyhole /><input id="reader-confirm" v-model="confirm" :type="reveal ? 'text' : 'password'"
                    autocomplete="new-password" placeholder="请再输入一次密码" maxlength="128" required />
                </div>
              </template>
              <p v-if="error || store.error" role="alert">{{ error || '暂时无法连接拾页，请检查服务后重试' }}</p>
              <button class="enter" type="submit">
                <Loader2 v-if="busy" class="animate-spin" :size="18" />
                {{ busy ? '请稍候' : login ? '登录' : recovering ? '重置密码' : '注册' }}
                <ArrowRight v-if="!busy" :size="18" />
              </button>
            </fieldset>
            <p class="change" v-if="!busy">
              {{ login ? '还没有账号？' : recovering ? '想起密码了？' : '已有账号？' }}
              <RouterLink class="text-link" :to="link(login ? 'register' : 'login')">
                {{ login ? '立即注册' : '返回登录' }}
              </RouterLink>
            </p>
          </form>
        </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
.reader-entry {
  --green:#194e43; --text:#1c342e; --soft:#66736d;
  color:var(--text); color-scheme:light;
  min-height:100vh; min-height:100svh; display:grid; place-items:center;
  padding:clamp(20px,5vw,80px);
  background:radial-gradient(ellipse at 14% 8%,#fbf8ef,transparent 72%),#ede9dc;
}
.binding {
  display:grid; grid-template-columns: 49% 51%; width:min(1060px,100%);
  min-height:clamp(610px,76vh,710px);
  overflow:hidden; border-radius:22px; background:#fffefa;
  box-shadow:0 30px 75px -32px #33391c40,0 3px 12px #49341c09,0 0 0 1px #51482610;
}
.jacket { padding:42px; background:#f5edda url('../assets/reading-lake.svg') center bottom /cover no-repeat }
.imprint { display:flex; align-items:center; gap:12px; color:#174d42; font-size:15px; font-weight:500; letter-spacing:.11em }
.imprint span { display:grid; place-items:center; width:43px; height:43px; color:white; background:#194e43; border-radius:12px }
.imprint b,h1 { font-family:"Songti SC", "Noto Serif SC", "SimSun", serif; font-weight:700 }
.imprint b { font-size:26px; letter-spacing:.08em }
.imprint i { height:16px; width:1px; background:#214e414d }
.paper { display:grid; place-items:center; padding:46px clamp(36px,5.7vw,85px) }
.inside { width:100%; max-width:365px }
h1 { font-size:clamp(31px,3vw,38px); letter-spacing:.04em; line-height:1.3; outline:none }
.intro,.change { font-size:15px; color:var(--soft); line-height:1.75 }
.intro { margin:10px 0 31px }
fieldset { min-width:0 }
.row { display:flex; justify-content:space-between; align-items:center }
label,.receipt strong { display:block; font-size:14px; font-weight:600 }
.entry-field { display:flex; align-items:center; gap:11px; padding-left:15px; background:#fffefa; height:50px; border:1px solid #d6d9ce; border-radius:10px; margin:9px 0 21px; color:#76867e; transition:border-color .16s,box-shadow .16s }
.entry-field:focus-within { border-color:var(--green); box-shadow:0 0 0 3px #194e4310 }
.entry-field > svg { width:18px; height:18px; flex-shrink:0 }
input { color:var(--text); background:none; border:0; width:100%; min-width:0; height:100%; font-size:15px; padding-right:8px }
input:focus-visible { outline:none; box-shadow:none }
input::placeholder { color:#869189 }
.entry-field button { display:grid; place-items:center; min-width:44px; height:44px }
.text-link { color:var(--green); font-size:14px; font-weight:600 }
.text-link:hover { text-decoration:underline; text-underline-offset:4px }
.enter { display:flex; justify-content:center; align-items:center; width:100%; gap:10px; min-height:50px; margin-top:8px; border-radius:10px; background:var(--green); font-size:16px; font-weight:600; color:white; transition:background-color .16s }
.enter:hover { background:#103e35 }
.enter:disabled { opacity:.72; cursor:wait }
.change { margin-top:25px; text-align:center; font-size:14px }
[role=alert] { color:#a23b26; font-size:14px; margin:10px 0 15px }
.receipt code { display:block; border:1px solid #cedbd1; border-radius:10px; background:#f0f6ef; font:600 17px/1.8 monospace; letter-spacing:.05em; color:var(--green); padding:15px; margin:10px 0; user-select:all; overflow-wrap:anywhere }
.receipt .enter { margin-top:30px }
@media(max-width:850px) {
  .binding { grid-template-columns:40% 60% }
  .jacket { padding:28px 20px }
  .imprint { gap:8px; font-size:13px }
}
@media(max-width:700px) {
  .reader-entry { padding:0; background:#fffefa; place-items:start center }
  .binding { grid-template-columns:100%; min-height:auto; border-radius:0; box-shadow:none }
  .jacket { background-position:center 36%; background-size:100% auto; padding:25px; height:clamp(120px,21svh,200px); position:relative }
  .jacket:before { content:''; position:absolute; inset:0; background:linear-gradient(155deg,#fbf3e0 3%,transparent 75%) }
  .imprint { position:relative }
  .paper { padding:35px 26px }
  .intro { margin-bottom:24px }
  input { font-size:16px }
}
</style>
