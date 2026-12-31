<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight, BookOpen, BookOpenCheck, Bookmark, Check, ChevronDown, Database,
  Home, Layers, List, Maximize2, Minimize2, Network, RefreshCw, RotateCcw,
  Search, SlidersHorizontal, Sparkles, Tags, UserRound, X } from 'lucide-vue-next'
import examples from '../data/algorithmExamples.json'
import AlgorithmBook from '../components/AlgorithmBook.vue'
import MathLine from '../components/MathLine.vue'
import AlgorithmTrace from '../components/AlgorithmTrace.vue'

const props = defineProps({ standalone: Boolean })
const trace = ref(null)
const chapters = [
  ['引子','RECOMMENDATION SYSTEM',Layers], ['从书库到首页','THE BOOK CATALOG',Database],
  ['读懂你的兴趣','READER PROFILE',UserRound], ['筛选候选书','CANDIDATE RECALL',Network],
  ['理解书的内容','CONTENT SIMILARITY',Tags], ['计算推荐分','HYBRID RANKING',SlidersHorizontal],
  ['生成你的书单','PERSONALIZED FEED',BookOpenCheck],
]
const { books, cases, stats } = examples
const chapter = ref(0), menu = ref(false), stage = ref(null), fullscreen = ref(false)
const active = ref(0), source = ref(0), batch = ref(0), pick = ref(0), pair = ref(0)
const withShelf = ref(true), recall = ref(0), blend = ref(45), inspecting = ref(0)
const demo = computed(() => cases[active.value])
const seed = computed(() => books[demo.value.shelf[0]])
const current = computed(() => demo.value.pages[batch.value])
const selected = computed(() => current.value[pick.value])
const currentBook = computed(() => books[selected.value.id])
const counts = computed(() => demo.value.counts)
const compare = computed(() => demo.value.pages[0][pair.value])
const other = computed(() => books[compare.value.id])
const sim = computed(() => demo.value.rows[compare.value.id].parts[1])
const num = n => n.toLocaleString('en-US')
const sourceInfo = computed(() => [
  [num(stats.pure_book_count), '本馆藏', '只保留图书，按作品去重。每本书的简介和标签描述它写了什么，评分记录描述谁读过它。'],
  [num(stats.total_users), '位历史读者', 'Spark 用训练集学习读者与书的偏好向量。即使两本书简介不同，被相似读者喜欢也会成为推荐线索。'],
  [num(stats.total_ratings), '条有效评分', '其中 ' + num(stats.train_ratings) + ' 条用于训练，' + num(stats.test_ratings) + ' 条留作测试。训练时看不到测试集中的评分。'],
])
const channels = ['协同推荐','语义向量','兴趣偏好','图书质量']
const colors = ['#8054ee','#b79cfc','#d5f747','#25232f']
const weights = computed(() => [blend.value,80-blend.value,12,8])
const ranked = computed(() => demo.value.pages[0].map(r => {
  const parts = demo.value.rows[r.id].parts
  const contributions = parts.map((p,i) => weights.value[i] * p / 100)
  return {id:r.id, parts, contributions, total: contributions.reduce((a,b) => a+b, 0)}
}).sort((a,b) => b.total-a.total))
const target = computed(() => ranked.value.slice(0,5).find(r => r.id === inspecting.value) || ranked.value[0])
const recallPaths = computed(() => demo.value.rows[selected.value.id]?.paths
  .map(i => ['个人 ALS','共同阅读','三级标签补充','主题补充'][i]).join('、'))
const recallInfo = computed(() => [
  ['ALS Fold-in', '历史评分让 Spark ALS 学到每本书的特征。新用户收藏后，固定这些特征，只计算这位读者的偏好向量，马上就能找书。', counts.value[0]],
  ['共同阅读', '从每本收藏出发，找出其他读者也常读的书。两路里有 ' + counts.value[2] + ' 本相同，合并时只保留一次。', counts.value[0]+counts.value[1]-counts.value[2]],
  ['标签与主题补充', '三级标签补入 ' + counts.value[3] + ' 本。' + (counts.value[4]
    ? '再从搜索和书架确认的主题里补入 ' + counts.value[4] + ' 本，避免小众兴趣被遗漏。'
    : '搜索和书架共同指向的主题已被覆盖，无需额外补书。'),counts.value[5]],
])
function choose(i) {
  active.value=i
  batch.value=pick.value=pair.value=inspecting.value=recall.value=0
  blend.value=45
  withShelf.value=true
}
const traceStep = computed(()=>[0,0,0,[1,2,3][recall.value],4,5,6][chapter.value])
function explain(start=traceStep.value){
  let bookIndex=0
  if(chapter.value===4) bookIndex=pair.value
  if(chapter.value===5) bookIndex=demo.value.pages[0].findIndex(r=>r.id===target.value.id)
  if(chapter.value===6 && !batch.value) bookIndex=pick.value
  trace.value.open(chapter.value===0?0:active.value,bookIndex,start)
}
function go(index) {
  if (index < 0 || index >= chapters.length) return
  menu.value = false
  chapter.value = index
  nextTick(()=>{ if(stage.value) stage.value.scrollTop=0 })
}
function restart() {
  choose(0)
  source.value=0
  go(0)
}
async function inspectBook(index) {
  pick.value=index
  await nextTick()
  const detail=stage.value?.querySelector('.chosen-book')
  if (detail && detail.getBoundingClientRect().top < stage.value.getBoundingClientRect().top)
    detail.scrollIntoView({block:'nearest'})
}
function step(delta) {
  if (chapter.value===2 && !withShelf.value && delta>0) withShelf.value=true
  go(chapter.value+delta)
}
function keydown(ev) {
  if (ev.key==='Escape') {menu.value=false;return}
  if (menu.value || ev.altKey || ev.ctrlKey || ev.metaKey || ev.target.closest?.('input,select,textarea')) return
  if (['ArrowLeft','ArrowRight','PageUp','PageDown','Home','End'].includes(ev.key)) {
    ev.preventDefault()
    if (ev.key==='Home') go(0)
    else if(ev.key==='End') go(6)
    else step(['ArrowLeft','PageUp'].includes(ev.key)?-1:1)
  }
}
let delta=0, last=0, touch=null
function wheel(e) {
  const el=stage.value
  if(!el || e.ctrlKey || menu.value || Math.abs(e.deltaY)<3) return
  const now=performance.now()
  if(el.scrollHeight>el.clientHeight+3 || now-last<750) return
  delta += e.deltaY
  if(Math.abs(delta)>=72){step(Math.sign(delta));delta=0;last=now}
}
function startTouch(e) {
  touch=e.target.closest('button,input,select,a') ? null : e.touches[0]
}
function endTouch(e) {
  if(!touch || menu.value)return
  const x=touch.clientX-e.changedTouches[0].clientX, y=touch.clientY-e.changedTouches[0].clientY
  if(Math.abs(x)>65 && Math.abs(x)>Math.abs(y)*1.5)step(Math.sign(x))
  touch=null
}
function syncFullscreen(){fullscreen.value=!!document.fullscreenElement}
async function toggleScreen(){
  try{
    if(document.fullscreenElement) await document.exitFullscreen()
    else await document.documentElement.requestFullscreen()
  }catch{canFullscreen.value=false}
}
const canFullscreen=ref(!!document.fullscreenEnabled)
onMounted(()=>{
  window.addEventListener('keydown',keydown)
  document.addEventListener('fullscreenchange',syncFullscreen)
})
onBeforeUnmount(()=>{
  window.removeEventListener('keydown',keydown)
  document.removeEventListener('fullscreenchange',syncFullscreen)
})
</script>

<template>
  <div class="story" @wheel.passive="wheel" @touchstart.passive="startTouch" @touchend.passive="endTouch">
    <aside class="rail">
      <button class="logo" aria-label="回到开场" @click="go(0)"><BookOpen :size="28" :stroke-width="2.5"/></button>
      <button class="menu-toggle" aria-label="章节目录" :aria-expanded="menu" @click="menu=!menu">
        <X v-if="menu"/><List v-else/>
      </button>
      <nav aria-label="章节导航">
        <button v-for="([name,,icon],i) in chapters" :key="name" :class="{on:i===chapter}" :aria-label="name"
          :aria-current="i===chapter?'step':undefined" @click="go(i)">
          <component :is="icon" :size="20" :stroke-width="1.85"/><span>{{ i }} · {{ name }}</span>
        </button>
      </nav>
      <button v-if="canFullscreen" class="screen" :title="fullscreen?'退出全屏':'全屏演示'" :aria-label="fullscreen?'退出全屏':'全屏演示'" @click="toggleScreen">
        <Minimize2 v-if="fullscreen" :size="19"/><Maximize2 v-else :size="19"/>
      </button>
    </aside>
    <div v-if="menu" class="backdrop" @click.self="menu=false">
      <div class="contents">
        <b>章节目录</b>
        <button v-for="([name,en],i) in chapters" :key="en" :class="{on:i===chapter}" @click="go(i)">
          <small>0{{i}}</small>{{name}}<ArrowRight v-if="i===chapter" :size="18"/>
        </button>
      </div>
    </div>
    <header>
      <div class="wordmark"><strong>拾页</strong><span></span><b>推荐原理</b></div>
      <button class="open-trace" @click="explain()"><strong>∑</strong> 算法详解</button>
      <label v-if="chapter>=2" class="switcher">
        <Bookmark :size="15"/> {{ demo.label }}读者 <ChevronDown :size="15"/>
        <select :value="active" aria-label="切换读者场景" @change="choose(Number($event.target.value))">
          <option v-for="(c,i) in cases" :key="c.label" :value="i">{{ c.label }}读者</option>
        </select>
      </label>
      <a v-if="!props.standalone" href="/" class="exit"><Home :size="16"/><span>回到首页</span></a>
      <button v-else class="exit" aria-label="重新开始演示" @click="restart"><RotateCcw :size="16"/><span>重新开始</span></button>
    </header>
    <main ref="stage" class="stage">
      <section :key="chapter" class="spread" :class="'ch'+chapter" :aria-label="chapters[chapter][0]">
        <div class="copy">
          <div class="heading">
            <h1 v-if="chapter===0">下一本书，<br/>为什么是<span class="highlight">它</span>？</h1>
            <h1 v-else>{{ chapters[chapter][0] }}</h1>
            <sup>{{chapter}}</sup>
          </div>
          <p class="english">{{chapters[chapter][1]}}</p>
          <template v-if="chapter===0">
            <p class="intro">搜了「科幻」，又收藏了《三体》。<br/>还没打过分，首页怎么就推荐了《三体Ⅱ》？</p>
            <p>《地光》只有 0.379 分，为什么还能排在<br class="desktop"/> 0.537 分的《看见》前面？</p>
            <button class="action" @click="explain(0)">跟着三本书算一遍 <ArrowRight :size="19"/></button>
            <button class="more-math" @click="go(1)">浏览推荐流程 <ArrowRight :size="16"/></button>
          </template>
          <template v-else-if="chapter===1">
            <p>你打开首页前，系统已经整理好书库，用历史评分训练了推荐模型，也把图书简介变成了向量。</p>
            <div class="stat-tabs">
              <button v-for="([amount,label],i) in sourceInfo" :key="label" :class="{chosen:source===i}" @click="source=i">
                <strong>{{amount}}</strong><span>{{label}}</span>
              </button>
            </div>
            <p class="note" :key="source">{{sourceInfo[source][2]}}</p>
            <button class="action" @click="go(2)">选择一本书 <ArrowRight :size="18"/></button>
          </template>
          <template v-else-if="chapter===2">
            <p>没有历史评分，系统也能从搜索和收藏里学习。选一个场景，看首页前三本怎样变化。</p>
            <div class="pickers">
              <button v-for="(c,i) in cases" :key="c.label" @click="choose(i)" :class="{chosen:active===i}" :aria-pressed="active===i">
                <span>{{c.label}}</span><b>{{i===4?'五本不同主题的书':books[c.shelf[0]].title}}</b><Check v-if="active===i" :size="17"/>
              </button>
            </div>
          </template>
          <template v-else-if="chapter===3">
            <p>系统先找出 {{counts[5]}} 本值得比较的书。收藏用来估算个人偏好，共同阅读用来找其他读者也读过的书，标签再补上遗漏。</p>
            <div class="steps">
              <button v-for="([name],i) in recallInfo" :key="name" :class="{chosen:recall===i}" @click="recall=i">
                <small>0{{i+1}}</small>{{name}}<ArrowRight :size="16"/>
              </button>
            </div>
            <p class="note" :key="recall">{{recallInfo[recall][1]}}</p>
            <button class="more-math" @click="explain()">查看{{['个人 ALS','共同阅读','标签分'][recall]}}怎么算 <ArrowRight :size="16"/></button>
          </template>
          <template v-else-if="chapter===4">
            <p>《{{seed.title}}》的主类目是「{{seed.category}}」。要看出更具体的偏好，还需要标准主题和 DeepSeek 细标签。</p>
            <div class="tag-list"><span>主类目</span><b>{{seed.category}}</b></div>
            <div class="tag-list"><span>标准主题</span><b v-for="t in seed.topics" :key="t" :class="{shared:other.topics.includes(t)}">{{t}}</b></div>
            <div class="tag-list"><span>细标签</span><b v-for="t in seed.tags" :key="t" :class="{shared:other.tags.includes(t)}">{{t}}</b></div>
            <p class="note">绿色表示两本书共有的主题和细标签。系统会综合多个标签，越常见的标签影响越小。兴趣分中，主类目占三分之一，主题和细标签合占三分之二。</p>
            <button class="more-math" @click="explain(3)">查看每个标签的贡献 <ArrowRight :size="16"/></button>
          </template>
          <template v-else-if="chapter===5">
            <p>协同分由 20% 个人 ALS 和 80% 共同阅读组成。拖动滑块，比较侧重读者行为和侧重图书内容时，哪些书会往前排。</p>
            <div class="weight-bar"><i v-for="(w,i) in weights" :key="i" :style="{width:w+'%',background:colors[i]}"/></div>
            <div class="legend">
              <span v-for="(label,i) in channels" :key="label"><i :style="{background:colors[i]}"/>{{label}} <b>{{weights[i]}}%</b></span>
            </div>
            <input v-model.number="blend" type="range" min="0" max="80" aria-label="协同推荐权重" :aria-valuetext="blend+'%'"/>
            <div class="range-labels"><span>更看内容</span><button @click="blend=45"><RotateCcw :size="13"/>恢复默认</button><span>更看读者行为</span></div>
            <p class="note">这里用首批 12 本书做局部试算。实际首页还会按主题重排，试算不会改变你的书架或真实推荐。</p>
            <button class="more-math" @click="explain()">查看默认权重下的完整算式 <ArrowRight :size="16"/></button>
          </template>
          <template v-else>
            <p v-if="!batch && active!==4">搜索和收藏共同指向「{{demo.focus}}」，系统优先展示这个主题，再用融合推荐补齐。</p>
            <p v-else>系统结合整个书架，给常读的主题更多位置，也给相似读者喜欢的其他作品留出空间。换批时会跳过已展示的书。</p>
            <div class="chosen-book" :key="selected.id">
              <small>NO. {{String(pick+1).padStart(2,'0')}} &nbsp; / &nbsp; 融合分 {{selected.score.toFixed(3)}}</small>
              <h2>《{{currentBook.title}}》</h2>
              <p>{{currentBook.author}} · {{currentBook.category}}</p>
              <p v-if="batch===0">入选途径 · {{recallPaths}}</p>
              <p><Sparkles :size="16"/>{{selected.reason}}</p>
            </div>
            <div class="end-actions">
              <button class="action" @click="batch=(batch+1)%3;pick=0"><RefreshCw :size="17"/>{{batch===2?'回到首批':'换一批'}}</button>
              <button class="plain" @click="go(2)">换个读者 <ArrowRight :size="15"/></button>
            </div>
            <button class="more-math" @click="explain(6)">对比首批融合分和首页排名 <ArrowRight :size="16"/></button>
          </template>
        </div>
        <div class="visual" :key="active">
          <AlgorithmBook v-if="chapter===0"/>
          <template v-else-if="chapter===1">
            <svg class="funnel" viewBox="0 0 520 455" role="img" aria-label="从全部图书到候选集，再到首页十二本">
              <defs><pattern id="dots" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="1" fill="#7954e8"/></pattern></defs>
              <g stroke="#201c31" stroke-width="2" stroke-linejoin="round">
                <path d="M62 106L123 204Q260 276 397 204L458 106Z" fill="#efeaff"/>
                <ellipse cx="260" cy="106" rx="198" ry="56" fill="white"/>
                <ellipse cx="260" cy="106" rx="181" ry="46" fill="url(#dots)" opacity=".32"/>
                <path d="M123 232L179 311Q260 350 341 311L397 232Q260 302 123 232Z" fill="#ad90ff"/>
                <path d="M179 338L230 403Q260 423 290 403L341 338Q260 377 179 338Z" fill="#d6ff41"/>
              </g>
              <g v-for="n in 7" :key="n" :transform="'translate('+(122+(n-1)*46)+' '+(83+Math.abs(n-4)*5)+') rotate('+(n-4)*9+')'">
                <g class="fall" :style="{animationDelay:-n*.42+'s'}">
                  <rect x="-14" y="-23" width="30" height="42" rx="2" fill="#161326"/>
                  <rect x="-17" y="-27" width="30" height="42" rx="2" :fill="(n+source)%3===0?'#d3ff3d':n%2?'#a383ff':'#fff'" stroke="#151020" stroke-width="1.8"/>
                  <path d="M-11 -27V15M-6 -17H8M-6 -11H3" stroke="#151020" stroke-width="1.5"/>
                </g>
              </g>
              <g text-anchor="middle" fill="#1e1832" font-size="21" font-weight="800">
                <text x="260" y="206">{{num(stats.pure_book_count)}} 本馆藏</text>
                <text x="260" y="311">{{counts[5]}} 本候选</text>
                <text x="260" y="394">12</text>
              </g>
            </svg>
            <p class="caption">以{{demo.label}}场景为例 · 每位读者的候选数量不同</p>
          </template>
          <template v-else-if="chapter===2">
            <div class="seg">
              <button :class="{chosen:!withShelf}" @click="withShelf=false">刚注册</button>
              <button :class="{chosen:withShelf}" @click="withShelf=true">搜索并收藏后</button>
            </div>
            <div v-if="withShelf" class="behavior">
              <div><Search :size="17"/><span>{{demo.queries.join('、')}}</span></div>
              <div><Bookmark :size="17"/><span>{{demo.shelf.map(id=>books[id].title).join('、')}}</span></div>
            </div>
            <p v-else class="cold">没有搜索、收藏或历史评分，先按加权星级排序。</p>
            <div class="trio" :key="String(withShelf)">
              <figure v-for="(id,i) in (withShelf?demo.pages[0].map(r=>r.id):examples.cold).slice(0,3)" :key="id" :style="{'--delay':i*.09+'s'}">
                <small>0{{i+1}}</small>
                <div class="cover"><img :src="books[id].cover" :alt="books[id].title" @error="$event.target.hidden=true"/><span>{{books[id].title}}</span></div>
                <figcaption>{{books[id].title}}</figcaption>
              </figure>
            </div>
            <p class="caption">{{withShelf?'首批推荐前三本 · 已排除书架上的书':'冷启动推荐前三本 · 兼顾评分和评分人数'}}</p>
          </template>
          <template v-else-if="chapter===3">
            <div class="recall-figure">
              <svg viewBox="0 0 500 308" role="img" aria-label="ALS 和共同阅读候选交集">
                <circle cx="173" cy="143" r="126" fill="#ede7ff" stroke="#8a62f2" stroke-width="2"/>
                <g :opacity="recall>=1?1:.18">
                  <circle cx="327" cy="143" r="126" fill="#e7ff99" fill-opacity=".64" stroke="#292438" stroke-width="2"/>
                  <path d="M250 43.3a126 126 0 0 1 0 199.4a126 126 0 0 1 0-199.4" fill="#ac91ff" stroke="#292438" stroke-width="1.6"/>
                </g>
                <g text-anchor="middle" fill="#17141d" font-size="16">
                  <text x="132" y="122">ALS</text><text x="132" y="171" font-size="40" font-weight="800">{{counts[0]}}</text>
                  <g v-if="recall>=1"><text x="367" y="122">共同阅读</text><text x="367" y="171" font-size="40" font-weight="800">{{counts[1]}}</text>
                    <text x="250" y="130">重合</text><text x="250" y="165" font-size="27" font-weight="800">{{counts[2]}}</text>
                  </g>
                </g>
              </svg>
              <div class="sum" :key="recall">
                <span v-if="recall===0">个人 ALS 召回 <b>{{counts[0]}}</b> 本</span>
                <MathLine v-else :tex="recall===1 ? counts[0]+'+'+counts[1]+'-'+counts[2]+'='+recallInfo[1][2] : recallInfo[1][2]+'+'+counts[3]+'+'+counts[4]+'='+counts[5]"/>
              </div>
              <p class="caption">已排除收藏 · 三步合计 {{counts[5]}} 本候选 · 面积仅作示意</p>
            </div>
          </template>
          <template v-else-if="chapter===4">
            <div class="match">
              <div class="seg">
                <button v-for="i in [0,2,11]" :key="i" :class="{chosen:pair===i}" @click="pair=i">第 {{i+1}} 本</button>
              </div>
              <div class="duo">
                <figure v-for="id in [demo.shelf[0],compare.id]" :key="id">
                  <div class="cover"><img :src="books[id].cover" :alt="books[id].title" @error="$event.target.hidden=true"/><span>{{books[id].title}}</span></div>
                  <figcaption>{{books[id].title}}</figcaption>
                </figure>
                <div class="between"><span>语义分</span><b>{{sim.toFixed(3)}}</b><i><em :style="{width:sim*100+'%'}"/></i></div>
              </div>
              <div class="tag-line"><b v-for="t in other.tags" :key="t" :class="{shared:seed.tags.includes(t)}">{{t}}</b></div>
              <p class="caption">BGE 用 1,024 维向量比较候选书和读者兴趣有多相近<br/>兴趣向量来自 75% 书架均值和 25% 近期搜索，合成后归一化</p>
            </div>
          </template>
          <template v-else-if="chapter===5">
            <div class="scores">
              <div class="chart-title"><b>试算前五名</b><span>点击查看分数构成</span></div>
              <button v-for="(row,i) in ranked.slice(0,5)" :key="row.id" :class="{chosen:target.id===row.id}" @click="inspecting=row.id">
                <small>0{{i+1}}</small><strong>{{books[row.id].title}}</strong><b>{{row.total.toFixed(3)}}</b>
                <span class="bar"><i v-for="(p,j) in row.contributions" :key="j" :style="{width:p*100+'%',background:colors[j]}"/></span>
              </button>
              <div class="calculation">
                <b>{{books[target.id].title}} · 加权贡献</b>
                <div><span v-for="(n,i) in target.contributions" :key="i">{{n.toFixed(3)}}<em>{{i===3?'≈':'+'}}</em></span><strong>{{target.total.toFixed(3)}}</strong></div>
              </div>
            </div>
          </template>
          <template v-else>
            <div class="shelf-head"><b>首页推荐 / 12 本</b><span>第 {{batch+1}} 批，共 3 批</span></div>
            <div class="shelf-grid" :key="batch">
              <button v-for="(r,i) in current" :key="r.id" :aria-label="books[r.id].title" :title="books[r.id].title" :aria-pressed="i===pick" @click="inspectBook(i)" :style="{'--delay':i*.025+'s'}">
                <div class="cover"><img :src="books[r.id].cover" :alt="books[r.id].title" @error="$event.target.hidden=true"/><span>{{books[r.id].title}}</span></div>
                <small>{{String(i+1).padStart(2,'0')}}</small>
              </button>
            </div>
            <p class="caption">点击封面，查看推荐理由 · 首页按账号在当前标签页记住最近 120 本</p>
          </template>
        </div>
      </section>
    </main>
    <button v-if="chapter>0" class="turn back" aria-label="上一章" @click="step(-1)"><i/></button>
    <button class="turn next" :aria-label="chapter===6?'重新开始':'下一章'" @click="chapter===6?restart():step(1)">
      <RotateCcw v-if="chapter===6" :size="29"/><i v-else/>
    </button>
    <footer>
      <div class="bottom-line">
        <span><b>0{{chapter}}</b> / 06 &nbsp; {{chapters[chapter][0]}}</span>
        <span v-if="chapter===0" class="desktop">按 ← → 或滚动鼠标翻页</span>
        <span v-else class="desktop">拾页推荐引擎 · NeoDB 图书数据 · 离线示例</span>
        <button v-if="chapter!==6" @click="step(1)">{{chapters[chapter+1][0]}} <ArrowRight :size="16"/></button>
        <button v-else @click="restart">重新开始 <RotateCcw :size="15"/></button>
      </div>
      <div class="tracks"><button v-for="([title],i) in chapters" :title="title" :key="title" :aria-label="'跳到'+title" :class="{done:i<=chapter}" @click="go(i)"/></div>
    </footer>
    <AlgorithmTrace ref="trace"/>
  </div>
</template>

<style scoped src="./algorithm.css"></style>
