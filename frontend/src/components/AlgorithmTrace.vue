<script setup>
import { computed, nextTick, ref } from 'vue'
import { ArrowLeft, ArrowRight, X, ChevronDown } from 'lucide-vue-next'
import MathLine from './MathLine.vue'
import data from '../data/algorithmExamples.json'

const { books, cases, training:t, stats } = data
const tabs = ['训练与画像','个人 ALS','共同阅读','标签补书','语义向量','加权求和','首页重排']

const dialog = ref(null), main = ref(null), pos = ref(0), scene = ref(0), step = ref(0)
const dim = ref(0), signal = ref(0)
const demo = computed(()=>cases[scene.value])
const page = computed(()=>demo.value.pages[0])
const item = computed(()=>page.value[pos.value])
const row = computed(()=>demo.value.rows[item.value.id])
const book = computed(()=>books[item.value.id])
const seed = computed(()=>books[row.value.seed])
const parts = computed(()=>row.value.parts)
const path = computed(()=>row.value.paths.map(i=>['个人 ALS','共同阅读','标签补充','主题补充'][i]).join(' + '))
const rawOrder = computed(()=>[...page.value].sort((a,b)=>b.score-a.score))
const rank = id=>rawOrder.value.findIndex(x=>x.id===id)+1
const f=(n,d=4)=>Number(n).toFixed(d)
const source = computed(()=>row.value.labels[signal.value])
const groups = computed(()=>source.value.hits.map((hits,j)=>{
  const list=hits.map(([name,freq,n])=>({name,freq,n,v:freq/Math.sqrt(source.value.size)*Math.sqrt(50/(50+n))}))
  const sum=list.reduce((a,x)=>a+x.v,0)
  return {name:['细标签','标准主题'][j],list,sum,score:1-Math.exp(-sum)}
}))
const conflict = computed(()=>groups.value[0].score+groups.value[1].score>2*source.value.value+1e-6)
const weights=[.45,.35,.12,.08]
const file = ['build_recall.py · build()','recall.py · fold_in()','build_recall.py · top_lists()','detail_tags.py · scores()','recommender.py · _interest()','recommender.py · recommend_for_user()','recommender.py · _confirmed_focus() / _mix_refresh()']

const titles = ['还没打过分，系统知道什么？','收藏怎么反映我的口味？','哪些人给两本书都打过分？','两路都没选中，还有机会吗？','搜了关键词，分数一定更高吗？','每一步的结果怎样加起来？','为什么低分书也能排在前面？']
const names=['个人 ALS','共同阅读','标签补充','主题补充']
const onlyScore=ref(false)
const byShelf = computed(()=>demo.value.shelf.map(i=>books[i].title).join('、'))
const commonSim=computed(()=>row.value.common/Math.sqrt((seed.value.n+10)*(book.value.n+10)))
const available = computed(()=>demo.value.counts[0]+demo.value.counts[1]-demo.value.counts[2])
const casesToSee = computed(()=>scene.value===0 ? [0,2,8] : [0,1,2])
const outcomes = computed(()=>casesToSee.value.map(i=>{
  const x=page.value[i], a=demo.value.rows[x.id]
  const evidence = [
    a.paths.map(j=>names[j]).join('、'),
    a.als ? '入选 · '+f(a.als,3) : '未入选',
    a.common+' 人 · '+(a.coread ? f(a.coread,3) : '未入选'),
    a.paths.includes(2) ? '标签补入' : '标签分 '+f(a.detail,3),
    f(a.shelfOnly,3)+' → '+f(a.parts[1],3),
    '融合分 '+f(x.score,3),
    '第 '+rank(x.id)+' → 第 '+(i+1)+' 本'
  ]
  return {i,book:books[x.id],value:evidence[step.value]}
}))
const headlines = ['三本书，三种入选原因','哪些书被 ALS 找到？','共同评分人数与本路分数','标签在这里补进了谁？','只看收藏 → 加入搜索','分数高就一定排得靠前吗？','仅按分数 → 实际首页']

const review = computed(()=>onlyScore.value ? rawOrder.value : page.value)
const mode = computed(()=>demo.value.shelf.length===1)
const q = computed(()=>demo.value.queries.join('、'))
const queryDelta=computed(()=>parts.value[1]-row.value.shelfOnly)
const hit = computed(()=>groups.value.flatMap(g=>g.list).at(0))
const formulas = computed(()=>{
 const a=row.value, c=demo.value, b=book.value, p=parts.value, g=groups.value
 const tex=String.raw
 const n=dim.value
 const r=hit.value
 return {
   conf:tex`c=1+${t.alpha}|r-3|`,
   fold:tex`(Y^\top Y+${t.alpha} Z^\top Z+${t.reg}n I)u=${1+t.alpha}\sum_{z\in Z} z`,
   dot:tex`u_{${n+1}} y_{${n+1}}=${f(c.vector[n])}\times(${f(a.factor[n])})\approx ${f(c.vector[n]*a.factor[n],5)}`,
   als:tex`A=\frac{${f(a.raw,6)}}{${f(c.peak,6)}}\approx ${f(a.als)}`,
   common:tex`s=\frac{${a.common}}{\sqrt{(${seed.value.n}+10)(${b.n}+10)}}\approx ${f(commonSim.value,5)}`,
   normalized:tex`R=\frac{${f(commonSim.value,5)}}{${f(a.baseline,5)}}\approx ${f(a.coread)}`,
   collab:tex`C=0.2\times ${f(a.als)}+0.8\times ${f(a.coread)}\approx ${f(p[0])}`,
   pool:tex`${c.counts[0]}+${c.counts[1]}-${c.counts[2]}=${available.value}`,
   add:tex`${available.value}+${c.counts[3]}+${c.counts[4]}=${c.counts[5]}`,
   vote:r?tex`\frac{${r.freq}}{\sqrt{${source.value.size}}}\sqrt{\frac{50}{50+${r.n}}}\approx ${f(r.v)}`:'',
   label:tex`\frac{${f(g[0].score)}+${f(conflict.value?0:g[1].score)}}{2}\approx ${f(source.value.value)}`,
   both:tex`T=0.75\times ${f(a.labels[0].value)}+0.25\times ${f(a.labels[1].value)}\approx ${f(a.detail)}`,
   interest:tex`I=\frac{1}{3}\times\frac{${a.same}}{${c.shelf.length}}+\frac{2}{3}\times ${f(a.detail)}\approx ${f(p[2])}`,
   semantic:tex`0.35\times ${f(p[1],6)}\approx ${f(.35*p[1],5)}`,
   quality:tex`Q=\frac{${b.points}+${t.m}\times ${f(t.mean,5)}}{5(${b.n}+${t.m})}\approx ${f(p[3],5)}`,
   sum:tex`S\approx ${f(item.value.score,6)}`,
   scores:p.map((v,i)=>tex`${f(v,5)}\times ${Math.round(weights[i]*100)}\%\approx ${f(v*weights[i],5)}`)
 }
})

function resetScroll(){ nextTick(()=>{main.value.scrollTop=0}) }
function jump(i){
  onlyScore.value=false
  step.value=i
  resetScroll()
  nextTick(()=>dialog.value.querySelector('.trace-nav [aria-current]')?.scrollIntoView({block:'nearest',inline:'nearest'}))
}
function open(s,b,i){
  scene.value=s
  pos.value=b
  dim.value=signal.value=0
  dialog.value.showModal()
  jump(i)
}
function onKey(e){
  if(e.target.closest('select,input')) return
  if(e.key==='ArrowRight' && step.value<6) jump(step.value+1)
  if(e.key==='ArrowLeft' && step.value>0) jump(step.value-1)
}
defineExpose({open})
</script>

<template>
<Teleport to="body">
<dialog ref="dialog" class="trace" aria-label="算法逐步拆解" @keydown.stop="onKey" @click.self="dialog.close()">
  <div class="sheet">
    <div class="top">
      <span class="mark">∑</span><b>算法拆解</b>
      <div class="fields">
        <label>{{demo.label}}读者<ChevronDown :size="15"/>
          <select v-model.number="scene" aria-label="演算读者" @change="pos=0;resetScroll()">
            <option v-for="(c,i) in cases" :key="i" :value="i">{{c.label}}读者</option>
          </select>
        </label>
        <label class="selectbook"><span>第 {{pos+1}} 本 · {{book.title}}</span><ChevronDown :size="15"/>
          <select v-model.number="pos" aria-label="演算首批推荐书" @change="resetScroll">
            <option v-for="(r,i) in page" :key="r.id" :value="i">第 {{i+1}} 本 · {{books[r.id].title}}</option>
          </select>
        </label>
      </div>
      <button class="close" @click="dialog.close()" aria-label="关闭算法拆解"><X :size="22"/></button>
    </div>
    <nav class="trace-nav" aria-label="计算步骤">
      <button v-for="(name,i) in tabs" :key="name" :aria-current="step===i?'step':undefined" @click="jump(i)">0{{i+1}} {{name}}</button>
    </nav>
    <div class="scroll" ref="main">
      <section class="casebar" aria-label="三本书对照">
        <div><b>{{headlines[step]}}</b><small>点封面，换一本看怎么算</small></div>
        <button v-for="x in outcomes" :key="x.i" :aria-pressed="pos===x.i" @click="pos=x.i">
          <img :src="x.book.cover" alt="" @error="$event.target.hidden=true"/>
          <span><strong>{{x.book.title}}</strong><small>{{x.value}}</small></span>
        </button>
      </section>
      <div class="trace-body" :key="step">
        <div class="explain">
          <div class="eyebrow">步骤 0{{step+1}} / 07　·　{{tabs[step]}}</div>
          <h2>{{titles[step]}}</h2>
          <template v-if="step===0">
            <p>小明刚注册，搜了「{{q}}」，收藏了《{{byShelf}}》。假如你是图书管理员，除了翻看书的内容，还可以看看其他读者是怎么选的。</p>
            <p><b>先想三个问题。</b>哪些书值得拿出来比较？每本书有多合口味？排在前面的书能不能回应小明这次的搜索？这三步分别叫召回、打分和重排。</p>
            <p v-if="scene===0">跟着上面三本书走一遍。《三体Ⅱ》被两种方法同时选中，《地光》差点落选，《看见》的分更高，最后却排在《地光》后面。</p>
            <p v-else>看上面三本书的入选途径。它们可能来自同一路，也可能来自不同的线索。每本书只进候选集合一次。</p>
            <details><summary>训练时，模型在学习什么？</summary>
              <p>隐式 ALS 把 4、5 星当作喜欢，偏好目标为 1，其他情况目标为 0。评分离 3 星越远，判断越有把握。未评分的组合权重最低，和 3 星一样为 1。</p>
              <MathLine tex="\min_{U,Y}\sum_{u,i}c_{ui}(p_{ui}-u^\top y_i)^2+\lambda\Omega"/>
              <p>p 是喜欢与否，c 是置信度。模型让预测值尽量接近目标，最后一项限制向量过大。先固定图书向量，更新读者向量，再反过来更新图书向量。交替 12 轮后，每本书得到 16 个数。</p>
              <p>只用 {{stats.train_ratings.toLocaleString()}} 条训练评分。另留 {{stats.test_ratings.toLocaleString()}} 条测试。统计页的星级误差衡量另一套显式 ALS 的预测表现。</p>
            </details>
          </template>
          <template v-else-if="step===1">
            <p>以前的读者已经帮系统学出了每本书的 16 个特征。可以把它们理解成 16 个坐标。哪些书经常被同一批人喜欢，模型就能从评分里学到它们之间的联系。</p>
            <p><b>现在只需要给小明找个位置。</b>把 {{demo.trained}} 本收藏当作正反馈，保持书的位置不变，只计算小明的 16 个数。这一步叫 Fold-in，所以不用等他评分，也不用重训全库。</p>
            <p>把小明和《{{book.title}}》对应的数相乘，再把 16 个乘积相加。原始分越高，模型越看好这本书。只留正分最高的 {{t.alsLimit}} 本。</p>
            <details><summary>展开 Fold-in 方程和 16 个乘积</summary>
              <p>Y 包含所有书的向量，Z 只含有效收藏，n 是有效收藏数。求下面方程里的 u，得到小明的位置。I 是单位矩阵。</p>
              <MathLine :tex="formulas.fold"/>
              <p>每根柱子对应一个乘积，长度代表绝对值。紫色加分，灰色减分。点击可查看该维的计算。</p>
              <div class="dims"><button v-for="(v,i) in row.factor" :key="i" :aria-label="'第'+(i+1)+'维'" :aria-pressed="dim===i" @click="dim=i"><i :style="{height:Math.max(2,48*Math.abs(v*demo.vector[i])/Math.max(...row.factor.map((a,j)=>Math.abs(a*demo.vector[j]))))+'px',background:v*demo.vector[i]<0?'#aaa6b7':'#8054ee'}"></i>{{i+1}}</button></div>
              <MathLine :tex="formulas.dot"/>
            </details>
          </template>
          <template v-else-if="step===2">
            <p>刚才是模型预测。现在直接翻评分记录，问一个更简单的问题。<b>给《{{seed.title}}》打过分的人里，有多少也评过《{{book.title}}》？</b></p>
            <p>这里有 {{row.common}} 人，低分也算。只比人数，畅销书会占便宜。所以要考虑两本书各自有多少读者。两边各加 10，可以减小样本太少造成的偶然性。</p>
            <p>每本收藏保留最相关的 {{t.neighborLimit}} 本。同一本书被多本收藏找到时，取最高分。两条路都可用时，系统给个人 ALS 两成权重，共同阅读八成权重。</p>
            <details><summary>为什么还要除以最高分？</summary>
              <p>ALS 的原始分和共同阅读的相似度尺度不同。各自除以本路最高值，两边才都在 0 到 1 之间。得到 1，表示在这一路排到最高分。</p>
            </details>
          </template>
          <template v-else-if="step===3">
            <p>两路合并后有 {{available}} 本。{{scene===0?'《地光》既没进个人 ALS 的前 96 本，也没有人同时给它和《三体》打过分。只靠这两路，小明就看不到它了。':'这两路依赖历史评分，读过的人少的书容易漏掉。'}}</p>
            <p v-if="scene===0"><b>为什么《地光》还能回来？</b>它的细标签有「月球间谍」「太空政治」，和《三体》没有一个字面相同的细标签。把这些词归到标准主题后，两本书却都命中了「科幻小说」「宇宙探索」「未来科技」。</p>
            <p v-else>DeepSeek 已经为书生成具体的细标签。本地规则再把用词不同的细标签归入标准主题。两本书只要主题相通，也有机会被选中。</p>
            <p>排除收藏和已经入选的书，按标签分最多补 {{t.extraLimit}} 本。这次补了 {{demo.counts[3]}} 本，{{demo.counts[4]?'再按确认的主题补 '+demo.counts[4]+' 本':'确认的主题已经覆盖，无需再补'}}。标签还会参与后面的兴趣打分。</p>
            <MathLine :tex="formulas.add"/>
            <details><summary>一张标签值多少分？</summary>
              <p>同一个标签在收藏或搜索中出现 f 次，来源数为 n，全库带它的书有 k 本。越常见的标签越难区分兴趣，所以票值会小一些。</p>
              <MathLine tex="w=\frac{f}{\sqrt{n}}\sqrt{\frac{50}{50+k}}"/>
              <template v-if="hit"><p>当前选中的来源里，「{{hit.name}}」出现 {{hit.freq}} 次，全库有 {{hit.n}} 本书带这个标签。</p><MathLine :tex="formulas.vote"/></template>
              <p>细标签、标准主题分别累加票值再压缩到 0～1，命中越多分越高，但增长会放缓。冲突的细分主题会屏蔽宽泛主题的加分。</p>
              <MathLine tex="g=1-\exp\left(-\sum_j w_j\right)"/>
            </details>
          </template>
          <template v-else-if="step===4">
            <p>候选名单已经有 {{demo.counts[5]}} 本。现在拿每本书的内容和小明的兴趣逐一比较。BGE 把书名、作者、分类、简介编码成 1,024 个数，近期搜索也用同一模型转换。</p>
            <p><b>可以把它们想成箭头。</b>先把书架上所有书的箭头取平均，再让搜索词把这个方向拉过去一点。候选书的方向越接近它，语义分就越高。</p>
            <p>搜「{{q}}」后，《{{book.title}}》的语义分{{queryDelta>0?'升高了':'降低了'}} {{f(Math.abs(queryDelta))}}。搜索改变了比较方向，对每本书的影响都可能不同。</p>
            <details><summary>向量夹角如何换成分数？</summary>
              <p>v 代表混合后的兴趣向量，b 代表这本书。把向量调整为单位长度，再做点积就是余弦相似度。系统把结果限制在 0 到 1。</p>
              <MathLine tex="V=\mathrm{clip}\!\left(\frac{b^\top v}{\lVert b\rVert\lVert v\rVert},0,1\right)"/>
              <p>模型为 BAAI/bge-large-zh-v1.5。没有可用的搜索向量时，就只看书架。</p>
            </details>
          </template>
          <template v-else-if="step===5">
            <p>现在有三个关于小明的线索。<b>协同分 C</b> 看其他读者的行为，<b>语义分 V</b> 看内容，<b>兴趣分 I</b> 看主类目、主题和细标签。还缺最后一项，书本身的口碑。</p>
            <p>《{{book.title}}》有 {{book.n}} 人评分，合计 {{book.points}} 星。为了避免只有几个人打满分的书排得过高，先补 {{t.m}} 个全库平均分，算出加权星级，再除以 5，得到<b>质量分 Q</b>。</p>
            <MathLine :tex="formulas.quality"/>
            <p>四项的权重由项目设定。用同一套权重给所有候选书打分。分数用来比较顺序，不能读成喜欢的概率。</p>
            <details><summary>缺少某种信号怎么办？</summary>
              <p>同样按协同、语义、兴趣、质量的顺序。没有 ALS 时用 0%、68%、20%、12%。没有语义向量时用 60%、0%、25%、15%。两者都缺、仍有行为线索时用 0%、0%、65%、35%。完全没行为时按加权星级推荐。</p>
            </details>
          </template>
          <template v-else>
            <p v-if="mode">小明搜了「{{q}}」，又收藏了《{{byShelf}}》。两条线索都指向「{{demo.focus}}」。系统把命中这个主题的书先放一组，其余书放在后面，<b>每组里再按融合分排序。</b></p>
            <p v-else>书架有多个兴趣。每本收藏投一票，最近搜索和书架确认的主题多拿一票。系统把不同主题的书穿插进结果，给已经频繁出现的主题少留些位置。</p>
            <p v-if="scene===0">《地光》只有 0.379 分，却排在 0.537 分的《看见》前面。前者命中了「科幻小说」，后者虽然和《三体》都属「中国文学」，却没有命中这次的主题。</p>
            <p>切换两种顺序试试。只按分数，《{{book.title}}》在这 12 本里排第 {{rank(item.id)}}。重排后{{rank(item.id)===pos+1?'仍排':'排到'}}第 {{pos+1}}，书的得分没有变。</p>
            <details><summary>点击换一批，会一直推荐同类书吗？</summary>
              <p>系统先跳过已展示、已收藏和能识别的重复版本。新用户的 12 个位置最多留 8 个给书架主题，有离线 ALS 的用户最多留 4 个。曝光越多，同一主题继续出现的优先级就越低。其他位置从融合结果补齐。</p>
              <MathLine tex="P_t=\frac{\mathrm{votes}_t}{1+\mathrm{exposure}_t}"/>
            </details>
          </template>
        </div>
        <div class="evidence" :key="scene+'-'+pos+'-'+step">
          <div class="identity">
            <img :src="book.cover" alt="" @error="$event.target.hidden=true"/>
            <div><small>{{demo.label}}读者　·　当前跟踪的书</small><h3>{{book.title}}</h3><span>入选途径 · {{path}}</span></div>
          </div>
          <template v-if="step===0">
            <b>第一条线索　收藏</b>
            <p>《{{byShelf}}》告诉系统小明喜欢什么。收藏按一次 4 星强度的正反馈处理，不会向数据库写入评分。</p>
            <b>第二条线索　搜索</b>
            <p>「{{q}}」告诉系统他最近想找什么。搜索参与语义、标签和主题判断，不进入个人 ALS。</p>
            <details><summary>为什么 4 星对应一次正反馈？</summary>
              <p>r 为星级。先减 3 得到信号，再求置信度 c。4 星对应信号 1，置信度 6。</p>
              <MathLine :tex="formulas.conf"/>
              <div class="stars"><div v-for="n in 5" :key="n"><small>{{n}} 星</small><strong>{{n>3?'+':''}}{{n-3}}</strong><span>置信度 {{1+t.alpha*Math.abs(n-3)}}</span></div></div>
            </details>
            <div class="result">没有评分也能开始。下一步只拿收藏去算个人 ALS。</div>
          </template>
          <template v-else-if="step===1">
            <b>① 对应相乘，再把 16 项加起来</b>
            <p>u 是小明的偏好，y 是这本书的特征。</p>
            <MathLine tex="a=u_1 y_1+u_2 y_2+\cdots+u_{16} y_{16}"/>
            <p>这本书的原始分为 {{f(row.raw,6)}}。实际最高分为 {{f(demo.peak,6)}}。</p>
            <b>② 进入前 {{t.alsLimit}} 的正分再除以最高分</b>
            <MathLine v-if="row.als" :tex="formulas.als"/>
            <p v-else>{{row.raw<=0?'原始分没有超过 0':'分数没有进入前 '+t.alsLimit+' 名'}}，所以这一路记 0。</p>
            <div class="result">个人 ALS 分 A 为 {{f(row.als)}}。{{row.als?'已入选，下一步看共同阅读能加多少分。':'这一路没选中，还可以通过共同阅读或标签入选。'}}</div>
          </template>
          <template v-else-if="step===2">
            <b>① {{row.common}} 位共同评分者，如何换成相似度？</b>
            <p>《{{seed.title}}》有 {{seed.n}} 人评分，《{{book.title}}》有 {{book.n}} 人评分。</p>
            <MathLine :tex="formulas.common"/>
            <template v-if="row.coread"><p>除以这本收藏的最高相似度，得到共同阅读分 R。</p><MathLine :tex="formulas.normalized"/></template>
            <p v-else>没有进入任何一本收藏的前 {{t.neighborLimit}} 名，共同阅读分 R 记为 0。上面以第一本收藏为例。</p>
            <b>② 和上一步的个人 ALS 分合并</b>
            <MathLine :tex="formulas.collab"/>
            <div class="result">协同分 C 为 {{f(parts[0])}}。两路名单有 {{demo.counts[2]}} 本重复，去重后共 {{available}} 本。<MathLine :tex="formulas.pool"/></div>
          </template>
          <template v-else-if="step===3">
            <div class="signals"><button v-for="(a,i) in row.labels" :key="i" :aria-pressed="i===signal" @click="signal=i">{{i?'搜索':'书架'}} {{f(a.value)}}</button></div>
            <div v-for="(g,i) in groups" :key="i" class="taggroup">
              <b>{{g.name}} · {{i && conflict?'冲突，计 0':f(g.score)}}</b>
              <div v-for="v in g.list" :key="v.name" class="line"><span>{{v.name}} × {{v.freq}}</span><small>全库 {{v.n}} 本</small><span>{{f(v.v)}} 票</span></div>
              <small v-if="!g.list.length">没有命中</small>
            </div>
            <p>细标签与标准主题各占一半，得到{{signal?'搜索':'书架'}}匹配分。</p>
            <MathLine :tex="formulas.label"/>
            <p>书架占 75%，搜索占 25%，合成标签分 T。</p>
            <MathLine :tex="formulas.both"/>
            <p>书架里有 {{row.same}} 本属于「{{book.category}}」。同类比例占三分之一，标签分占三分之二。</p>
            <MathLine :tex="formulas.interest"/>
            <div class="result">兴趣分 I 为 {{f(parts[2])}}。{{row.paths.includes(2)?'这本书靠标签补进了候选名单。':row.paths.includes(3)?'这本书由兴趣主题补入。':'已在协同候选里，标签只加分，不重复入选。'}}</div>
          </template>
          <template v-else-if="step===4">
            <b>书架方向占 75%，搜索方向占 25%</b>
            <MathLine tex="v=0.75\,\bar b_{\rm shelf}+0.25\,q_{\rm search}"/>
            <p>同一本书，比较小明的两种兴趣方向。</p>
            <div v-for="(value,i) in [row.shelfOnly,parts[1]]" :key="i" class="sim-meter">
              <span>{{i?'加上搜索':'只看收藏'}}</span><div><i :style="{width:value*100+'%'}"/></div><b>{{f(value)}}</b>
            </div>
            <p>只改变语义计算中的搜索信号，候选名单保持不变。主题优先会在最后一步单独处理。</p>
            <div class="result">采用搜索和收藏合成的语义分 V。它在最终融合里占 35%。<MathLine :tex="formulas.semantic"/></div>
          </template>
          <template v-else-if="step===5">
            <b>按项目默认权重，把四项贡献相加</b>
            <MathLine tex="S=0.45C+0.35V+0.12I+0.08Q"/>
            <div v-for="(p,i) in parts" :key="i" class="line score">
              <b>{{['协同 C','语义 V','兴趣 I','质量 Q'][i]}}</b><MathLine :tex="formulas.scores[i]"/>
            </div>
            <div class="result"><MathLine :tex="formulas.sum"/>在首批 12 本里，只按分数排第 {{rank(item.id)}}。下一步再看首页位置。</div>
            <small>各行显示值经过四舍五入，合计取自引擎原始结果。</small>
          </template>
          <template v-else>
            <div class="signals"><button :aria-pressed="onlyScore" @click="onlyScore=true">只按融合分</button><button :aria-pressed="!onlyScore" @click="onlyScore=false">实际首页</button></div>
            <small>固定首批 12 本做对照。<span v-if="mode">◆ 表示符合「{{demo.focus}}」。</span></small>
            <div class="rankline head"><span>名次</span><span>书名</span><span>融合分</span><span>{{onlyScore?'首页':'原名次'}}</span></div>
            <button v-for="(r,i) in review" :key="r.id" :aria-pressed="r.id===item.id" class="rankline" @click="pos=page.indexOf(r)"><span>{{i+1}}</span><span>{{mode && demo.rows[r.id].focus?'◆ ':''}}{{books[r.id].title}}</span><span>{{f(r.score,3)}}</span><b>{{onlyScore?page.indexOf(r)+1:rank(r.id)}}</b></button>
          </template>
        </div>
      </div>
      <p class="source">对应代码　data_pipeline/{{file[step]}}</p>
    </div>
    <div class="controls">
      <button @click="step ? jump(step-1) : dialog.close()"><ArrowLeft :size="16"/> {{step?'上一步':'返回演示'}}</button>
      <button class="nextstep" @click="step===6?dialog.close():jump(step+1)">{{step===6?'返回演示':tabs[step+1]}} <ArrowRight :size="16"/></button>
    </div>
  </div>
</dialog>
</Teleport>
</template>
<style scoped>
.trace{border:0;background:white;color:#1c1925;width:min(1120px,95vw);max-width:none;max-height:none;border-radius:20px;box-shadow:0 25px 90px #16112638;margin:auto;padding:0;font:15px/1.7 Arial,"Microsoft YaHei",sans-serif;color-scheme:light}
.trace::backdrop{background:#15102380;backdrop-filter:blur(5px)}
.sheet{display:flex;flex-direction:column;height:min(855px,94dvh);text-align:left}
.trace *{box-sizing:border-box}
.trace :is(button,select){background:none;padding:0;border:0;color:inherit;font:inherit;cursor:pointer}
.trace button:hover{color:#6d41dc}
.trace :is(h2,h3,p){margin:0}
.top,.fields,.controls,.trace-nav,.identity,.line,.controls button,.top label,.signals,.ratio{display:flex;align-items:center}
.top,.controls{padding:16px 3%;gap:12px}
.mark,.close{display:grid;place-items:center;width:34px;height:34px}
.mark{background:#dbfb54;border-radius:9px;font:bold 22px Arial}
.top>b{font-size:18px}
.fields{margin-left:auto;gap:10px}
.top label{position:relative;gap:6px;background:#f1edff;color:#5630b5;font-size:14px;padding:6px 13px;border-radius:7px}
.top label:focus-within{outline:2px solid #8456ed}
.top select{position:absolute;inset:0;width:100%;opacity:0}
.selectbook span,.rankline span:nth-child(2){white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.selectbook span{max-width:25vw}
.trace-nav{flex-shrink:0;overflow-x:auto;border-bottom:1px solid #dedbe7;gap:14px;padding:0 3%;justify-content:space-between;scrollbar-width:thin}
.trace-nav button{padding:9px 2px 13px;color:#615d6b;font-size:14px;white-space:nowrap;border-bottom:3px solid transparent}
.trace-nav button[aria-current]{font-weight:bold;color:#6742c4;border-color:#8054ee}
.scroll{overflow:auto;overscroll-behavior:contain;flex:1;scrollbar-width:thin}
.trace-body{padding:28px 4% 0;display:grid;grid-template-columns:1fr 1.06fr;align-items:start;gap:5%}
.eyebrow,.identity small{font-weight:bold;color:#6e42d2;font-size:13px;letter-spacing:.04em}
.explain h2{font-size:clamp(23px,2vw,31px);line-height:1.35;letter-spacing:-.03em;margin:7px 0 18px;font-weight:800}
.trace p{margin:12px 0;color:#484551}
.trace summary{font-weight:bold;color:#663dcb;cursor:pointer}
.trace details{margin-top:20px}
.trace code,.result{display:block;padding:11px 14px;margin:12px 0;border-radius:7px;overflow-wrap:anywhere;font:14px/1.8 Consolas,"Microsoft YaHei",sans-serif;background:white;font-variant-numeric:tabular-nums}
.trace details code{background:#f5f2ff}
.evidence{background:#f6f4fc;padding:20px 24px;border-radius:14px;font-size:14px;min-width:0;font-variant-numeric:tabular-nums}
.identity{gap:14px;margin-bottom:12px;border-bottom:1px solid #dedbe7;padding-bottom:14px}
.identity img{width:46px;height:66px;border-radius:3px;object-fit:cover;box-shadow:0 4px 10px #18112922}
.identity h3{font-size:19px;line-height:1.3;font-weight:800;padding:2px 0}
.identity span,.trace small{color:#696576;font-size:12px}
.stars{display:grid;grid-template-columns:repeat(5,1fr);text-align:center}
.stars strong{display:block;color:#6d41db;font-size:20px}
.stars span{font-size:12px}
.result{background:#defb71;font-weight:bold;margin-bottom:0}
.dims{display:flex;height:75px;gap:2px}
.dims button{flex:1;display:flex;flex-direction:column;gap:3px;align-items:center;justify-content:end;font-size:12px}
.dims button i{width:78%;border-radius:2px}
.dims [aria-pressed=true]{background:#e0fa7e}
.ratio span{height:33px;line-height:33px;text-align:center;color:white;background:#7445da;width:75%;font-weight:bold}
.ratio span+span{color:#201932;background:#dafa61;width:25%}
.signals{gap:8px}
.signals button{flex:1;background:white;border-radius:7px;padding:6px}
.signals button[aria-pressed=true]{background:#26202f;color:white}
.taggroup{margin-top:12px}
.taggroup>b{display:block}
.line{justify-content:space-between;gap:6px}
.line.score{padding:6px;border-bottom:1px solid #e1ddee}
.rankline{width:100%;display:grid;grid-template-columns:42px 1fr 65px 65px;text-align:left;line-height:1.8;align-items:center}
.rankline :is(b,span:nth-child(3)){text-align:right}
.rankline.head{color:#695ea1;font-size:13px;margin:10px 0 4px}
.trace .rankline[aria-pressed=true]{background:#dffd73}
.trace .source{padding:0 4%;font-size:12px;color:#6e687a;overflow-wrap:anywhere}
.controls{border-top:1px solid #ebe8f1;justify-content:space-between;padding-block:12px}
.controls button{gap:9px;font-size:14px;font-weight:600}
.controls .nextstep{background:#1b1722;color:white;padding:9px 18px;border-radius:7px}
.controls .nextstep:hover{background:#7043dd;color:white}
@media(max-width:820px){
.trace{width:100vw;border-radius:0}
.sheet{height:100dvh}
.trace-body{display:flex;flex-direction:column;gap:15px;padding:18px 5% 0}
.top>b,.mark{display:none}
.top,.controls{padding:10px 4%;gap:4px}
.fields{margin-left:0;margin-right:auto;gap:5px}
.selectbook span{max-width:36vw}
.top label{font-size:12px;padding:7px 8px}
.trace-nav{padding-inline:5%}
.evidence{width:100%;padding:15px 12px;font-size:13px}
.stars span{font-size:10px}
.trace code,.result{font-size:13px;padding:9px}
.rankline{grid-template-columns:33px 1fr 52px 59px;min-height:32px}
}

.trace{width:min(1180px,96vw)}
.sheet{height:min(915px,96dvh)}
.trace .top{padding-block:12px}
.trace-body{padding-top:21px}
.trace .casebar{margin:16px 4% 0;display:grid;grid-template-columns:1fr repeat(3,1.15fr);gap:10px;align-items:center}
.casebar>div,.casebar button span{display:flex;flex-direction:column;min-width:0}
.trace .casebar button{display:flex;align-items:center;text-align:left;gap:12px;padding:8px 12px;border:1px solid #e1deeb;border-radius:10px;min-width:0}
.casebar button[aria-pressed=true]{background:#f2eeff;border-color:#8852ef;box-shadow:0 0 0 1px #8852ef}
.casebar img{width:34px;height:48px;flex:none;border-radius:3px;object-fit:cover;box-shadow:0 2px 4px #23134a25}
.casebar strong,.casebar small{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.casebar button:hover{background:#faf9ff}
.casebar strong{font-size:15px}
.trace .result{font:600 14px/1.65 Arial,"Microsoft YaHei",sans-serif}
.trace .identity{margin-bottom:16px}
.trace .evidence p{margin:10px 0}
.sim-meter{display:grid;grid-template-columns:65px 1fr 56px;gap:8px;align-items:center;margin:18px 0}
.sim-meter div{height:12px;background:white;border-radius:6px}
.sim-meter i{height:100%;display:block;background:#ac96e9;border-radius:6px}
.sim-meter+.sim-meter i{background:#7045d1}
.trace .evidence .score{padding:3px}
@media(max-width:820px){
 .trace{width:100vw}
 .sheet{height:100dvh}
 .trace .casebar{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
 .casebar>div{grid-column:1/-1;flex-direction:row;justify-content:space-between;align-items:center;font-size:13px}
 .trace .casebar button{padding:6px 3px;flex-direction:column;gap:4px;text-align:center}
 .casebar button span{width:100%}
 .casebar strong{font-size:13px}
 .casebar button small{font-size:11px;white-space:normal;line-height:1.3}
 .casebar>div small{font-size:11px}
 .trace .evidence{padding-inline:10px}
 .trace .evidence .score{gap:3px;padding:2px}
 .trace .evidence .score b{font-size:12px}
}
@media(min-width:821px) and (max-height:920px){
 .trace .top{padding-block:9px}
 .trace-nav button{padding-block:6px 9px}
 .trace .casebar{margin-top:12px}
 .trace-body{padding-top:15px}
 .trace .evidence{padding:14px 19px}
 .trace .evidence .identity{margin-bottom:10px;padding-bottom:9px}
 .identity img,.identity small{display:none}
 .identity>div{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
 .identity h3{font-size:16px}
 .trace .evidence p{margin:7px 0}
 .trace .evidence .result{margin-top:8px;padding:8px 11px}
 .trace .controls{padding-block:8px}
 .trace .source{margin-block:8px}
 .taggroup{margin-top:6px}
 .trace .evidence .mathline{padding-block:4px}
}
</style>
