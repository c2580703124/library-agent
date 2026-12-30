/**
 * 生成前端用的三级标签映射：data/book_topics.csv → src/data/bookTopics.json
 *
 * 用法（在 frontend 目录执行）：
 *   node scripts/gen-book-topics.mjs ../data/book_topics.csv
 * 不传路径时默认读取 ../data/book_topics.csv。
 * 当 A 更新 book_topics.csv 后重新执行即可（输出为 work_id → { title, s: 二级主题[], t: 三级细标签[] }）。
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(__dirname, '..')
const input = path.resolve(process.argv[2] || path.join(root, '..', 'data', 'book_topics.csv'))
const output = path.join(root, 'src', 'data', 'bookTopics.json')

function parseCsv(text) {
  const src = text.replace(/^\uFEFF/, '')
  const rows = []
  let row = []
  let field = ''
  let inQuotes = false
  for (let i = 0; i < src.length; i++) {
    const ch = src[i]
    if (inQuotes) {
      if (ch === '"') {
        if (src[i + 1] === '"') {
          field += '"'
          i++
        } else {
          inQuotes = false
        }
      } else {
        field += ch
      }
    } else if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      row.push(field)
      field = ''
    } else if (ch === '\n') {
      row.push(field)
      rows.push(row)
      row = []
      field = ''
    } else if (ch !== '\r') {
      field += ch
    }
  }
  if (field.length || row.length) {
    row.push(field)
    rows.push(row)
  }
  return rows
}

const splitList = (value) =>
  String(value || '')
    .split('、')
    .map((s) => s.trim())
    .filter(Boolean)

const raw = fs.readFileSync(input, 'utf8')
const rows = parseCsv(raw)
const header = rows.shift().map((h) => h.trim())
const idx = (name) => header.indexOf(name)
const cols = {
  id: idx('work_id'),
  title: idx('书名'),
  topics: idx('二级标准主题'),
  tags: idx('三级细标签'),
}
if (Object.values(cols).some((i) => i < 0)) {
  console.error('表头不符合预期：', header.join(','))
  process.exit(1)
}

const map = {}
const entries = []
for (const r of rows) {
  const id = String(r[cols.id] || '').trim()
  if (!id) continue
  const entry = {
    title: String(r[cols.title] || '').trim(),
    s: [...new Set(splitList(r[cols.topics]))],
    t: [...new Set(splitList(r[cols.tags]))],
  }
  entries.push([Number(id) || id, entry])
}
entries.sort((a, b) => Number(a[0]) - Number(b[0]))
for (const [id, entry] of entries) map[String(id)] = entry

fs.mkdirSync(path.dirname(output), { recursive: true })
fs.writeFileSync(output, JSON.stringify(map), 'utf8')
const size = fs.statSync(output).size
console.log(`[ok] ${entries.length} books -> ${path.relative(root, output)} (${(size / 1024).toFixed(1)} KB)`)
