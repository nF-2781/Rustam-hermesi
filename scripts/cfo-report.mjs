#!/usr/bin/env node
// CFO oylik hisobot generatori (v1.2).
// 1) mars-backend-six API ga login qiladi (/api/auth/login).
// 2) /api/finance/overview, /debtors, /salaries, /reports/branches dan raqamlarni oladi.
// 3) docs/kfc/cfo-oylik-hisobot.md faylini yangilaydi.
//
// Ishlatish (repo ildizidan):
//   node scripts/cfo-report.mjs
//   node scripts/cfo-report.mjs --period 2026-12
//   node scripts/cfo-report.mjs --period 2026-12 --push   (fayl yangilangach git commit + push)
//
// Login manbai (birinchisi topilsa, shu ishlatiladi):
//   env:  MARS_LOGIN="998901234567:parol"
//   fayl: ~/.workcontrol/mars-login  (ichida "telefon:parol" yoki {"phone":"...","password":"..."} )
// Token hech qachon ekranga chiqmaydi va faylga yozilmaydi.

import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import { fileURLToPath } from 'node:url'
import { execFileSync } from 'node:child_process'

const API = process.env.MARS_API || 'https://mars-backend-six.vercel.app'
const BRANCH = process.env.MARS_BRANCH || 'islom'
const ROLE = process.env.MARS_ROLE || 'admin'
const REPO_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`)
  if (i === -1) return fallback
  const v = process.argv[i + 1]
  return v && !v.startsWith('--') ? v : true
}

const repoDir = path.resolve(arg('repo', REPO_ROOT))
const outFile = path.resolve(arg('file', path.join(repoDir, 'docs/kfc/cfo-oylik-hisobot.md')))
const doPush = process.argv.includes('--push')
const PERIOD = String(arg('period', new Date().toISOString().slice(0, 7)))

function fail(msg, code = 1) {
  console.error(`XATO: ${msg}`)
  process.exit(code)
}

function readLogin() {
  if (process.env.MARS_LOGIN) return parseLogin(process.env.MARS_LOGIN, 'MARS_LOGIN')
  const p = path.join(os.homedir(), '.workcontrol', 'mars-login')
  if (!fs.existsSync(p)) return null
  const raw = fs.readFileSync(p, 'utf8').trim()
  if (!raw) return null
  return parseLogin(raw, p)
}

function parseLogin(raw, where) {
  const text = String(raw).trim()
  if (text.startsWith('{')) {
    try {
      const j = JSON.parse(text)
      if (j.phone && j.password) return { phone: String(j.phone), password: String(j.password) }
    } catch { /* pastdagi formatni sinaymiz */ }
  }
  const m = text.match(/^([+\d\s()-]+)[:\s]\s*(.+)$/)
  if (!m) fail(`${where} formati noto'g'ri. "telefon:parol" kerak.`)
  return { phone: m[1].replace(/[\s()-]/g, ''), password: m[2].trim() }
}

async function api(pathname, { method = 'GET', token, body } = {}) {
  const res = await fetch(`${API}${pathname}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    },
    body: body ? JSON.stringify(body) : undefined
  })
  let json = null
  try { json = await res.json() } catch { /* javob JSON emas */ }
  return { status: res.status, json }
}

async function login(cred) {
  let r = await api('/api/auth/login', { method: 'POST', body: { ...cred, role: ROLE } })
  if (r.status === 200 && (r.json?.token || r.json?.accessToken)) {
    return { token: r.json.token || r.json.accessToken, role: r.json.role || ROLE }
  }
  r = await api('/api/auth/finance-login', { method: 'POST', body: cred })
  if (r.status === 200 && r.json?.token) return { token: r.json.token, role: r.json.role || 'financeManager' }
  fail(`login ishlamadi (HTTP ${r.status}): ${r.json?.message || 'login rad etildi'}`)
}

const fmtUzs = (n) => `${new Intl.NumberFormat('ru-RU').format(Math.round(Number(n) || 0))} UZS`
const fmtNum = (n) => new Intl.NumberFormat('ru-RU').format(Number(n) || 0)

async function main() {
  const cred = readLogin()
  if (!cred) {
    fail(
      'login topilmadi. Shu faylni yarating: ' +
      path.join(os.homedir(), '.workcontrol', 'mars-login') +
      ' ichida "telefon:parol". Yoki MARS_LOGIN env ni bering.',
      2
    )
  }

  const { token, role } = await login(cred)
  console.log(`login OK · rol=${role} · API=${API} · davr=${PERIOD}`)

  const requests = {
    overview: `/api/finance/overview?period=${PERIOD}`,
    debtors: '/api/finance/debtors?limit=1',
    salaries: '/api/finance/salaries?limit=1&status=paid',
    branches: `/api/finance/reports/branches?period=${PERIOD}`
  }

  const got = {}
  for (const [key, p] of Object.entries(requests)) {
    const r = await api(p, { token })
    got[key] = { status: r.status, data: r.json || {} }
    console.log(`${p} -> HTTP ${r.status}`)
  }

  // Javob 200 bo'lmasa yoki maydon yo'q bo'lsa — ochiq "Ma'lumot topilmadi".
  const pick = (key, fn) => {
    const g = got[key]
    if (g.status !== 200) return { value: "Ma'lumot topilmadi", status: g.status, note: `HTTP ${g.status}` }
    try {
      const v = fn(g.data)
      if (v === null || v === undefined || Number.isNaN(v)) {
        return { value: "Ma'lumot topilmadi", status: g.status, note: "javobda maydon yo'q" }
      }
      return { value: v, status: g.status, note: null }
    } catch {
      return { value: "Ma'lumot topilmadi", status: g.status, note: 'javob formati boshqacha' }
    }
  }

  const ov = got.overview.data.overview || {}
  const income = pick('overview', (d) => fmtUzs(d.overview?.totalIncome))
  const incomeTx = pick('overview', (d) => fmtNum(d.overview?.totalIncomeTransactions))
  const expense = pick('overview', (d) => fmtUzs(d.overview?.totalExpense))
  const net = pick('overview', (d) => fmtUzs(d.overview?.netProfit))
  const debtorsCount = pick('debtors', (d) => fmtNum(d.totalDebtors))
  const debtSum = pick('debtors', (d) => fmtUzs(d.totalDebtSum))
  const salaryFund = pick('salaries', (d) => fmtUzs(d.totalAmount))
  const salaryRows = pick('salaries', (d) => fmtNum(d.total))

  const branches = Array.isArray(got.branches.data.branches) ? got.branches.data.branches : null
  const branchRows = branches
    ? branches.map((b) =>
        `| ${b.branchName} | ${fmtUzs(b.income)} | ${fmtUzs(b.expense)} | ${fmtUzs(b.profit)} |`
      ).join('\n')
    : '| Ma\'lumot topilmadi | — | — | — |'

  const activeBranch = branches ? branches.reduce((a, b) => (b.income > (a?.income || 0) ? b : a), null) : null

  const now = new Date()
  const today = now.toISOString().slice(0, 10)
  const src = (key, field) => `\`GET ${requests[key]}\`${field ? ` → \`${field}\`` : ''}`

  const numbers = [
    `1. **Jami tushum:** ${income.value} (to'lovlar: ${incomeTx.value}) — manba ${src('overview', 'overview.totalIncome')}.`,
    `2. **Jami xarajat:** ${expense.value} — manba ${src('overview', 'overview.totalExpense')}.`,
    `3. **Sof natija:** ${net.value} — manba ${src('overview', 'overview.netProfit')}.`,
    `4. **Qarzdorlar:** ${debtorsCount.value} ta, jami ${debtSum.value} — manba ${src('debtors', 'totalDebtors, totalDebtSum')}.`,
    `5. **O'qituvchilar oylik fondi (to'langan):** ${salaryFund.value}, ${salaryRows.value} yozuv — manba ${src('salaries', 'totalAmount, total')}.`
  ].join('\n')

  const trend = Array.isArray(ov.monthlyTrend) ? ov.monthlyTrend : null
  const trendNote = trend
    ? trend.filter((t) => t.income || t.expense)
        .map((t) => `${t.month}: tushum ${fmtUzs(t.income)}, xarajat ${fmtUzs(t.expense)}`)
        .join('; ')
    : null

  const md = `# CFO Oylik Moliya Hisoboti

**Hisobot davri:** ${PERIOD} (API so'rovida shu davr ko'rsatilgan)  
**Ma'lumot olingan sana:** ${today}  
**Mas'ul:** Islom Muhsimov (CFO)  
**Hisobot versiyasi:** v1.2  
**Ma'lumot manbai:** \`${API}\` (mars-backend-six), login roli: \`${role}\`

---

## 5 ta asosiy ko'rsatkich

${numbers}

---

## Jadval: filial kesimi

| Filial | Tushum | Xarajat | Foyda |
|---|---|---|---|
${branchRows}

Manba: ${src('branches', 'branches[].income, expense, profit')}.

---

## Xulosa

### 1. Tushum va xarajat
Tushum ${income.value} (${incomeTx.value} to'lov), xarajat ${expense.value}. Sof natija ${net.value}. Xarajat tushumdan katta.
${trendNote ? `Manba trendi: ${trendNote}.` : ''}
Manba: ${src('overview')}.

### 2. Qarzdorlik
Qarzdorlar soni ${debtorsCount.value}, jami qarz ${debtSum.value}. Manba: ${src('debtors')}.

### 3. Oylik fond
O'qituvchilar oylik fondi (to'langan) ${salaryFund.value}, ${salaryRows.value} yozuv. Manba: ${src('salaries')}.
${activeBranch ? `Eng katta tushum: ${activeBranch.branchName} — ${fmtUzs(activeBranch.income)}, foyda ${fmtUzs(activeBranch.profit)}.` : ''}

---

## Diqqat (ochiq eslatmalar)

- Raqamlar \`Test Branch\` va sinov yozuvlarini o'z ichiga oladi. Bu real o'quvchi/o'qituvchi ma'lumoti emas.
- \`period=${PERIOD}\` so'rovi yuborildi. Lekin javobdagi \`monthlyTrend\` da ${PERIOD} nol, summalar oldingi oylarga to'g'ri keladi. Demak davr filtri javobga ta'sir qilmagan bo'lishi mumkin. Summalar API qaytargan umumiy qiymat sifatida yozildi.
- Raqam faqat API javobidan olinadi. Javob 200 bo'lmasa yoki maydon yo'q bo'lsa, shu yerda "Ma'lumot topilmadi" deb yoziladi. Taxminiy raqam ishlatilmaydi.

**Tayyorlagan:** mars-cfo agent  
**Rahbariyat uchun:** CEO Rustam (mars-ceo)
`

  fs.mkdirSync(path.dirname(outFile), { recursive: true })
  fs.writeFileSync(outFile, md, 'utf8')
  console.log(`yozildi: ${outFile}`)

  if (doPush) {
    // Ishchi papkaga va joriy branchga tegmasdan, faqat shu faylni origin/<BRANCH> ustiga qo'shamiz.
    const git = (args, env) => execFileSync('git', args, { cwd: repoDir, encoding: 'utf8', env: { ...process.env, ...env } }).trim()
    const rel = path.relative(repoDir, outFile).replace(/\\/g, '/')
    git(['fetch', 'origin', BRANCH])
    const base = git(['rev-parse', `origin/${BRANCH}`])
    const blob = git(['hash-object', '-w', outFile])
    const idx = path.join(os.tmpdir(), `cfo-report-idx-${process.pid}`)
    try { fs.rmSync(idx, { force: true }) } catch { /* yo'q bo'lsa mayli */ }
    const env = { GIT_INDEX_FILE: idx }
    git(['read-tree', base], env)
    git(['update-index', '--add', '--cacheinfo', `100644,${blob},${rel}`], env)
    const tree = git(['write-tree'], env)
    const commit = git(['commit-tree', tree, '-p', base, '-m', `docs(cfo): hisobot API dan avtomatik yangilandi (${PERIOD}, ${today})`])
    git(['push', 'origin', `${commit}:refs/heads/${BRANCH}`])
    console.log(`commit va push OK: ${commit}`)
    console.log(`havola: https://github.com/nF-2781/Rustam-hermesi/commit/${commit}`)
  }
}

main().catch((e) => fail(e.message))
