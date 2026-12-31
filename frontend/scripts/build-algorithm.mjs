// Run inside frontend: node scripts/build-algorithm.mjs [output.html]
// The HTML contains local NeoDB covers. Keep it out of Git like the covers directory.
import { build } from 'vite'
import vue from '@vitejs/plugin-vue'
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const output = path.resolve(process.argv[2] || path.join(root, 'dist/algorithm-offline.html'))
const covers = path.resolve(root, '..', process.env.COVERS_DIR || 'data/recommend/covers')
const mime = { '.jpg':'jpeg', '.jpeg':'jpeg', '.webp':'webp', '.png':'png' }

const bundle = await build({
  root, configFile:false, publicDir:false,
  define:{'process.env.NODE_ENV':'"production"'},
  plugins:[vue(), {
    name:'standalone-story',
    enforce:'pre',
    resolveId(id) { if(id === 'virtual:story') return '\0virtual:story' },
    load(id) {
      if(id === '\0virtual:story') return [
        "import {createApp} from 'vue'",
        "import View from '/src/views/AlgorithmView.vue'",
        "createApp(View, {standalone:true}).mount('#app')"
      ].join('\n')
      if(!id.endsWith('/src/data/algorithmExamples.json')) return
      const data = JSON.parse(readFileSync(id, 'utf8'))
      for(const book of Object.values(data.books)) {
        const file = path.basename(book.cover)
        const type = mime[path.extname(file).toLowerCase()]
        if(!type) throw Error('Unsupported cover: ' + file)
        book.cover = 'data:image/' + type + ';base64,' + readFileSync(path.join(covers,file)).toString('base64')
      }
      return JSON.stringify(data)
    }
  }],
  build:{
    write:false, cssCodeSplit:false, minify:'esbuild', assetsInlineLimit:2_000_000,
    rollupOptions:{input:'virtual:story',output:{format:'iife',inlineDynamicImports:true}}
  }
})
const files = bundle.output
const js = files.find(f=>f.type==='chunk').code.replace(/<\/script/gi,'<\\/script')
const css = files.filter(f=>f.fileName.endsWith('.css')).map(f=>f.source).join('\n')
if(!css || !js.includes('data:image/')) throw Error('Missing styles or covers')
if(!css.includes('base64,') || /url\((?!['"]?data:)/.test(css)) throw Error('External font URL in offline story')
const html = [
  '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>下一本书，为什么是它？ · 拾页推荐原理</title>',
  '<style>body{margin:0}button,input,select{font:inherit}img{display:block}img[hidden]{display:none}',
  css,'</style></head><body><div id="app"></div><script>',js,'</script></body></html>'
].join('\n')
mkdirSync(path.dirname(output), {recursive:true})
writeFileSync(output, html)
console.log(output, Math.round(Buffer.byteLength(html)/1024), 'KiB')
