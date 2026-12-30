import { ref } from 'vue'

// 翻页音效：默认关闭，开启后记住选择；用 Web Audio 合成纸页翻动声，不引入任何音频资源
const KEY = 'library-agent.pageSound'

function readSaved() {
  try {
    return localStorage.getItem(KEY) === '1'
  } catch {
    return false
  }
}

export const soundOn = ref(readSaved())

let ctx = null

function getCtx() {
  const AC = window.AudioContext || window.webkitAudioContext
  if (!AC) return null
  if (!ctx) ctx = new AC()
  if (ctx.state === 'suspended') ctx.resume().catch(() => {})
  return ctx
}

// 合成一声纸页翻动：带通滤波的白噪声，频率由低到高扫过并快速衰减
export function playPageTurn() {
  if (!soundOn.value || typeof window === 'undefined') return
  try {
    const audio = getCtx()
    if (!audio) return
    const dur = 0.28
    const rate = audio.sampleRate
    const buffer = audio.createBuffer(1, Math.floor(rate * dur), rate)
    const data = buffer.getChannelData(0)
    for (let i = 0; i < data.length; i++) {
      const t = i / data.length
      // 前 15% 起势、随后衰减，模拟纸页被拨起的摩擦
      const env = t < 0.15 ? t / 0.15 : Math.pow(1 - (t - 0.15) / 0.85, 2.1)
      data[i] = (Math.random() * 2 - 1) * env
    }
    const src = audio.createBufferSource()
    src.buffer = buffer

    const filter = audio.createBiquadFilter()
    filter.type = 'bandpass'
    filter.Q.value = 0.85
    const now = audio.currentTime
    filter.frequency.setValueAtTime(1100, now)
    filter.frequency.exponentialRampToValueAtTime(2800, now + dur * 0.55)
    filter.frequency.exponentialRampToValueAtTime(1500, now + dur)

    const gain = audio.createGain()
    gain.gain.setValueAtTime(0.0001, now)
    gain.gain.exponentialRampToValueAtTime(0.09, now + 0.03)
    gain.gain.exponentialRampToValueAtTime(0.0001, now + dur)

    src.connect(filter)
    filter.connect(gain)
    gain.connect(audio.destination)
    src.start(now)
    src.stop(now + dur)
  } catch {
    /* 浏览器不支持或音频上下文被拦截时静默失败，不影响功能 */
  }
}

export function toggleSound() {
  soundOn.value = !soundOn.value
  try {
    localStorage.setItem(KEY, soundOn.value ? '1' : '0')
  } catch {
    /* ignore */
  }
  if (soundOn.value) playPageTurn()
  return soundOn.value
}
