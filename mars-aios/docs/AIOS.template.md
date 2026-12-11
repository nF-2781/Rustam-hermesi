# MARS AIOS — Self-improvement / Digital organization / AaaS platformasi

**Loyiha:** MARS LMS SaaS API ustida qurilgan Agent Operating System (AIOS) va Agents-as-a-Service (AaaS) qatlami
**API manbasi:** `https://mars-backend-six.vercel.app` (`mars-backend`, Express + MongoDB, JWT)
**Repo:** `https://github.com/<github-username>/mars-aios` ← topshirishdan oldin o'z hisobingizdagi repo havolasi bilan almashtiriladi
**Sana:** 28.11.2026
**Holat:** ishlaydigan kod + avtomatik tekshiruv (67/67 endpoint, 10/10 test)

---

## 0. Bir sahifada xulosa

MARS LMS API'si 29 router, 413 method+path yozuvi va 209 unikal GET yo'lini beradi. Shu API ustida **9 ta ixtisoslashgan agent**, ularni boshqaruvchi **kernel** (Identity, RBAC, ABAC, State, Memory, A2A, Self-improvement) va **67 ta real endpoint**dan iborat AIOS qurildi.

Uchta qat'iy qoida butun tizimni belgilaydi:

1. **API — yagona haqiqat manbasi.** Agentlar MongoDB'ga to'g'ridan-to'g'ri ulanmaydi, faqat REST orqali o'qiydi. Har bir raqam yonida endpoint, query, HTTP status va vaqt (citation) turadi.
2. **Faqat o'qish.** Barcha manifestlar `GET` bilan cheklangan; bu manifest validatorida, API klientida va ABAC `RO-1` siyosatida uch marta majburlanadi.
3. **To'qilgan endpoint yo'q.** Har bir e'lon qilingan endpoint ikki mustaqil usulda tekshiriladi: backend routerlaridagi statik handler va deploy qilingan API'dagi live 404-test. Natija: **statik 67/67, live 67/67, xato 0**.

Topshiriq talablari qanday yopilgani:

| Talab | Qayerda | Isbot |
|---|---|---|
| RBAC | `src/policy/rbac.js`, 4-bo'lim | 10/10 test, `npm run demo` jadvali |
| ABAC | `src/policy/abac.js`, 5-bo'lim | 12 siyosat, 12 ssenariy demo |
| Identity | `src/identity/identity.js`, 3-bo'lim | Ed25519 pasport, imzo tekshiruvi testi |
| State | `src/kernel/state.js`, 6-bo'lim | FSM + journal + resume testi |
| Memory | `src/kernel/memory.js`, 7-bo'lim | 3 qatlam, promotion testi |
| A2A | `src/kernel/a2a.js`, 8-bo'lim | imzolangan envelope, routing testi |
| Self-improvement | `src/kernel/improvement.js`, 9-bo'lim | ball, EWMA, trend, takliflar |
| Agentlar API'dan | `src/agents/manifests/*.agent.json`, 10–11-bo'limlar | 67 endpoint, 0 to'qilgan |
| API real va ishlaydi | 2 va 12-bo'limlar | health 200, 404-test, audit fayli |

---

## 1. Nega aynan shunday arxitektura

Uchta muqobil ko'rib chiqildi:

| Variant | Muammo |
|---|---|
| Agentlar to'g'ridan-to'g'ri MongoDB'ga ulanadi | RBAC, filial izolyatsiyasi, audit va validatsiya chetlab o'tiladi; ikki xil haqiqat manbasi paydo bo'ladi |
| Har bir endpoint 1:1 "tool" qilinadi (209 ta) | Kontekst portlaydi, model noto'g'ri (o'chiruvchi) amalni tanlaydi, sxemalar eskiradi |
| **Tanlangan:** manifest + kernel + REST proksi | Har bir agent faqat o'z endpointlarini ko'radi; huquq uch qatlamda tekshiriladi; API o'zgarsa audit darhol ushlaydi |

AIOS — bu yangi biznes-logika emas, **boshqaruv qatlami**: u kim (Identity), nimaga haqli (RBAC/ABAC), qanday holatda (State), nimani eslaydi (Memory), kim bilan gaplashadi (A2A) va o'zini qanday yaxshilaydi (Self-improvement) savollariga javob beradi.

### Ish zanjiri (request lifecycle)

```
Human (MARS JWT) ──► IdentityKernel ──► Delegation (TTL, scope, permissions)
                                              │
Agent manifest ──► AgentRegistry ──► Passport (Ed25519, endpoint digest)
                                              │
                         ┌────────────────────▼─────────────────────┐
                         │              AgentRuntime                │
                         │  passport → delegation → RBAC → ABAC     │
                         │  → allowlist → MARS REST (GET) → PII     │
                         │  → citation → State journal → Memory     │
                         └────────────────────┬─────────────────────┘
                                              │
                    ┌─────────────────────────┼─────────────────────────┐
                    ▼                         ▼                         ▼
              StateStore                MemoryStore              SelfImprovement
          (FSM + ndjson journal)   (working/episodic/semantic)  (score, trend, taklif)
```

---

## 2. API haqiqiyligi: qanday tekshirildi

### 2.1 Tirikligi

`2026-11-28T09:41:23Z` holatiga ko'ra:

```http
GET https://mars-backend-six.vercel.app/api/health

200 OK
{"success":true,"message":"ok","db":"connected","uptime":292.94,"timestamp":"2026-11-28T09:41:23.465Z"}
```

`db: "connected"` — bu shunchaki veb-server emas, ma'lumotlar bazasi ham tirik.

### 2.2 Endpointlar soni va manbasi

| Ko'rsatkich | Qiymat | Manba |
|---|---:|---|
| Router fayllari | 29 | `mars-backend/src/router/*.router.js` |
| `router.<method>(...)` yozuvlari (mount aliaslari bilan) | 413 | `docs/api-surface.json` |
| Unikal GET yo'llari | 209 | `docs/api-surface.json` |
| AIOS e'lon qilgan unikal endpoint | 67 | 9 agent manifesti |
| Statik tekshiruvdan o'tgan | **67 / 67** | `scripts/verify-endpoints.js` |
| Live 404-testdan o'tgan | **67 / 67** | `scripts/verify-endpoints.js` |
| To'qilgan (mavjud bo'lmagan) endpoint | **0** | `docs/API-ENDPOINT-AUDIT.md` |

### 2.3 Nega 404-test ishonchli

Backend'da autentifikatsiya router darajasida `router.use(authenticate)` bilan birinchi bo'lib ishlaydi. Shuning uchun:

- mavjud va himoyalangan endpoint tokensiz so'rovga **401** qaytaradi;
- mavjud bo'lmagan yo'l esa global 404 handlerga tushadi va **404** qaytaradi:

```json
{"success":false,"message":"endpoint topilmadi: GET /api/nonexistent-xyz"}
```

Ya'ni **401 = endpoint bor, 404 = endpoint yo'q**. Auditda 67 ta endpointga tokensiz GET yuborildi: 66 tasi 401, `/api/health` 200. Bitta ham 404 yo'q.

### 2.4 Nega Swagger emas, router manbasi

`docs/MCP-STRATEGIYA.md` (loyihaning o'z hujjati) Swagger qamrovi ~60% ekanini qayd etadi: 157 path / 194 operation, routerlarda esa ~323 handler. Shu sababli statik audit **JSDoc emas, aynan router kodi** asosida qurildi — aks holda mavjud, lekin hujjatlashtirilmagan endpoint "to'qilgan" bo'lib ko'rinardi.

### 2.5 Autentifikatsiya va rollar (API'dan olingan fakt)

- `POST /api/auth/login` → access + refresh token; `POST /api/auth/refresh` rotatsiya; `POST /api/auth/logout` sessiyani bekor qiladi.
- JWT ichida `{ id, role, sid }`; har so'rovda sessiya bazadan tekshiriladi (`AuthSession`), bekor qilingan token rad etiladi.
- Routerlarda rol darvozasi: `authorize('owner','admin','mentor',...)`.
- Filial izolyatsiyasi: `req.branchId` admin yozuvidan olinadi, query'dan emas.
- `mcpAnalytics` roli va `ServiceAccount` modeli mavjud (`scripts/setup-mcp-service-account.js`) — bu agentlar uchun qonuniy, faqat-o'qish servis akkaunti.

**Auditda topilgan API nomuvofiqligi:** `ceo` va `superadmin` rollari `authorize(...)` ro'yxatlarida uchraydi, lekin `roleConfig`da yo'q — ya'ni ular bilan login qilib bo'lmaydi. AIOS shu sababli CEO vakolatini `owner` roli orqali modellashtiradi va buni yashirmaydi (§13).

---

## 3. Identity — agent va odam kimligi

### 3.1 Ikki xil subyekt

| Subyekt | Kim beradi | Isbot | Saqlanadigan narsa |
|---|---|---|---|
| **Odam** | MARS LMS | JWT + `GET /api/auth/me` | Hech qanday parol yo'q; faqat token (xotirada) |
| **Agent** | AIOS Kernel | Ed25519 imzolangan pasport | `did:mars:agent:<id>`, public key, capability digest |

Odam identifikatori **hech qachon agentdan olinmaydi**: `resolveHuman()` MARS'dan `role`, `branch`, mentor guruhlari va ota-ona farzandlarini qayta o'qiydi. Delegatsiya faqat backend allaqachon tan olgan vakolatni takrorlay oladi.

### 3.2 Agent pasporti

```json
{
  "did": "did:mars:agent:campus",
  "agentId": "campus",
  "credentialRole": "bm",
  "permissions": ["branch.overview", "branch.capacity", "..."],
  "capabilities": ["branch.overview", "branch.capacity", "..."],
  "endpointsDigest": "sha256(capability.endpoints)",
  "issuedAt": "...",
  "expiresAt": "...",
  "publicKey": "base64(spki)",
  "signature": "base64(ed25519(canonical(payload)))"
}
```

`endpointsDigest` — pasportning eng muhim maydoni. Agar manifestga bitta endpoint qo'shilsa yoki ruxsati o'zgarsa, digest o'zgaradi va eski pasport **"capability drift"** deb rad etiladi. Bu test bilan tasdiqlangan (`tests/kernel.test.js`, 1-test).

### 3.3 Delegatsiya (inson → agent)

```
grant = {
  id, agentId, did,
  subject: { humanId, role, branchId, groupIds, childIds },
  permissions: <inson rolining to'liq ruxsatlari>,
  scope: { branchId },
  purpose, issuedAt, expiresAt,
  signature: ed25519(kernel)
}
```

- **TTL** — default 1 soat (`AIOS_DELEGATION_TTL_SECONDS`).
- **Scope** — filial; ABAC `BR-1` buni har chaqiruvda qayta tekshiradi.
- **Attenuation (A2A)** — `deriveDelegation()` bola agentga ota delegatsiyaning nusxasini bermaydi: yangi grant yaratiladi, `agentId` o'zgaradi, ruxsatlar `ota ruxsatlari ∩ bola manifesti` bilan kesiladi, TTL qisqaradi.

Nega kernel imzolaydi, odamning shaxsiy kaliti emas: MARS API foydalanuvchi kalitini bermaydi. Shuning uchun odamning **JWT bilan tasdiqlangan kimligi** delegatsiyaga bog'lanadi, imzo esa kernel kaliti bilan qo'yiladi. Bu cheklov §13 da ochiq yozilgan.

### 3.4 Kalitlar va maxfiylik

- Kalitlar `.aios/keys/` da (gitignore), `0600` ruxsatda saqlanadi.
- Tokenlar xotirada; ixtiyoriy kesh fayli `.aios/tokens.json`, u ham gitignore.
- Token hech qachon agent javobiga, citation'ga, jurnalga yoki hisobotga tushmaydi.

---

## 4. RBAC — rol bo'yicha ruxsat

### 4.1 Ruxsat birligi — endpoint emas, capability

Agar ruxsat birligi "finance" bo'lsa, mentor "student-performance" so'rab, "finance-summary"ni ham olib qo'yardi. Shuning uchun har bir capability — alohida ruxsat:

```
analytics.finance_health  ≠  analytics.student_performance
branch.retention         ≠  branch.audit
```

### 4.2 Rol → capability matritsasi

| Rol (MARS JWT) | AIOS capability ruxsatlari | Agent |
|---|---|---|
| `owner`, `ceo`*, `superadmin`* | `*` (barchasi) | — (delegatsiya beruvchi) |
| `admin` | `branch.*` (8), `growth.*` (4), `analytics.branch_health`, `analytics.debtor_health`, `analytics.student_performance` | **signal** |
| `bm` | `branch.*` (8), `growth.*` (4), `analytics.branch_health`, `analytics.debtor_health`, `analytics.student_performance` | **campus** |
| `financeManager` | `finance.*` (5), `analytics.branch_health`, `analytics.finance_health`, `analytics.debtor_health` | **ledger** |
| `bugalter` | `finance.*` (5), `analytics.finance_health`, `analytics.debtor_health` | — |
| `mentor` | `mentor.*` (6), `analytics.student_performance` | **oracle** |
| `tutor` | `tutor.*` (3) | **navigator** |
| `parent` | `parent.*` (4) | **guardian** |
| `intern` | `intern.*` (3) | **intern-coach** |
| `student` | — (agent yo'q) | — |
| `auditor` | — (ataylab: audit roli operatsion ma'lumot olmaydi) | — |
| `mcpAnalytics` | `analytics.*` (5) | **atlas** |

\* `ceo`/`superadmin` backend `roleConfig`da yo'q (§2.5).

### 4.3 Muhim qaror: `analytics.branch_health` mentor uchun berilmagan

Backend mentorга `attendance-summary`ni ochadi, lekin `branch-overview`ni **ochmaydi**. AIOS'da ikkalasi bitta capability ichida bo'lgani uchun mentor bu capability'ni olmaydi. Bu ongli least-privilege qarori: "qisman ruxsat" bilan agentni chaqirishdan ko'ra, mentor uchun `analytics.student_performance` alohida ajratilgan (u backendda haqiqatan ruxsat etilgan).

### 4.4 Uch marta tekshirish

1. **Manifest validator** — `endpoint.permission` manifest `permissions` ichida bo'lmasa, server umuman ishga tushmaydi.
2. **Runtime RBAC** — delegatsiya ruxsatlari capability endpointlarini qoplashi shart.
3. **Backend RBAC** — noto'g'ri rol 403 oladi; bu "ikkinchi fikr" sifatida qabul qilinadi va auditga yoziladi.

---

## 5. ABAC — atribut bo'yicha ruxsat

RBAC "qaysi rol qanday intentga ega" deydi. ABAC "aynan shu so'rov, shu atributlar bilan, hozir bajarilishi mumkinmi" deydi. **Deny-overrides**: bitta mos deny butun chaqiruvni to'xtatadi.

### 5.1 Atributlar

| Manba | Atributlar |
|---|---|
| `subject` | `humanId`, `role`, `branchId`, `groupIds[]`, `childIds[]`, `agentId`, `delegationId`, `delegationExpiresAt` |
| `resource` | `branchId`, `groupId`, `childId`, `studentId`, `endpoint`, `dataClass` |
| `action` | `type` (`read`/`a2a`), `permission` |
| `environment` | `now`, `hour`, `agentId`, `purpose`, `a2aDepth`, `includePersonalData` |

### 5.2 Siyosatlar to'plami

| ID | Siyosat | Shart (qisqa) |
|---|---|---|
| `RO-1` | Faqat o'qish | `action.type ≠ read` → deny |
| `ID-1` | Delegatsiyasiz ish yo'q | `delegationId` yo'q → deny |
| `ID-2` | Muddati o'tgan grant | `expiresAt ≤ now` → deny |
| `ID-3` | Begona agent pasporti | `environment.agentId ≠ subject.agentId` → deny |
| `BR-1` | Filial izolyatsiyasi | `resource.branchId ≠ subject.branchId` (owner/CEO mustasno) |
| `GR-1` | Mentor faqat o'z guruhi | `groupId ∉ groupIds` → deny |
| `PA-1` | Ota-ona faqat o'z farzandi | `childId ∉ childIds` → deny |
| `PII-1` | Raw PII taqiqlanadi | `includePersonalData = true` → deny |
| `FI-1` | Moliya — e'lon qilingan maqsad | `purpose ∉ {analysis, reconciliation, reporting, operations}` → deny |
| `TIME-1/2` | Ish vaqti 06:00–22:00 | chegaradan tashqari → deny (owner/CEO mustasno) |
| `A2A-1` | Zanjir chuqurligi | `a2aDepth > 3` → deny |

### 5.3 Demo natijalari (haqiqiy chiqish)

| Ssenariy | Natija | Sabab |
|---|---|---|
| bm — o'z filiali | ALLOW | deny siyosati yo'q |
| bm — boshqa filial | **DENY** | `BR-1` |
| mentor — o'z guruhi | ALLOW | — |
| mentor — begona guruh | **DENY** | `GR-1` |
| parent — o'z farzandi | ALLOW | — |
| parent — begona farzand | **DENY** | `PA-1` |
| raw PII so'rovi | **DENY** | `PII-1` |
| muddati o'tgan delegatsiya | **DENY** | `ID-2` |
| ish vaqti 23:00 | **DENY** | `TIME-2` |
| moliya — noto'g'ri maqsad | **DENY** | `FI-1` |
| moliya — to'g'ri maqsad | ALLOW | — |
| yozuv amali (POST) | **DENY** | `RO-1` |

### 5.4 PII minimallashtirish

API'dan kelgan har bir javob `redact()` orqali o'tadi: `fullname` → `A***v`, `phone` → `***67`, `email` → `***@***`, `_id` saqlanadi (inson MARS ichida amal qila olishi uchun). Citation'da `redactions` soni ko'rinadi. Raw PII'ni so'rash `PII-1` bilan bloklanadi.

---

## 6. State — holat

### 6.1 Nega promise emas, FSM

Agent ishini to'xtatish, davom ettirish yoki insonga eskalatsiya qilish kerak bo'ladi. Shuning uchun har bir run — validatsiyalanadigan holat mashinasi:

```
created ──► authorized ──► planned ──► executing ──► validating ──► completed
   │             │             │            │              │
   └─────────────┴─────────────┴────────────┴──────────────┴──► denied / failed / escalated
                                                                     │
                                                              failed ──► created (retry)
```

- Ruxsat etilmagan o'tish (`created → completed`) **xato beradi**, jimgina o'tib ketmaydi.
- Har bir o'tish va qadam `.aios/journal.ndjson` ga append-only yoziladi: `taskId`, `from`, `to`, `stage`, `endpoint`, `status`.
- `state.json` — oxirgi 200 task snapshot'i; `resume(id)` yarim qolgan ishni qayta ochadi.
- `steps[]` ichida reja, har endpoint natijasi, PII mask soni, HTTP status bor.

### 6.2 Nima uchun bu "digital organization" uchun muhim

Tashkilotda ish bitta so'rov bilan tugamaydi: token muddati tugaydi, backend 500 beradi, inson tasdig'i kerak bo'ladi. FSM + journal "kim, qachon, qaysi huquq bilan, nimani oldi" savoliga qayta tiklanadigan javob beradi — bu audit va SLA uchun asos.

---

## 7. Memory — xotira

### 7.1 Uch qatlam

| Qatlam | Nima saqlaydi | Umri | Manzil |
|---|---|---|---|
| **Working** | joriy run eskizi | run tugaguncha (TTL) | xotira |
| **Episodic** | nima bo'ldi: task, endpointlar, latency, ball | oxirgi 200 run | `memory.json` |
| **Semantic** | tashkilot nimani o'rgandi: fakt, ishonch, dalillar | doimiy, 60 kunda decay | `memory.json` |

### 7.2 Promotion qoidasi

Bir marta ko'rilgan raqam — fakt emas, tasodif. Semantik fakt faqat **ikki mustaqil run** bir xil kuzatuvni bersa yaratiladi:

```
1-kuzatuv: confidence=0.70, promoted=false
2-kuzatuv: confidence=0.70, promoted=true   ← endi fakt
qarama-qarshi 3-kuzatuv: conflicts=1, confidence 0.70 → 0.50
```

### 7.3 Recall va decay

`recall(query, tags)` uch omil bilan reytinglaydi: matn mosligi (0.5), teg mosligi (0.3), ishonch (0.1) va yangilik (0.1). 60 kundan eski faktlar ishonchini yo'qotadi va 0.15 dan past bo'lsa o'chiriladi. Bu "xotira axlati"ning oldini oladi.

### 7.4 Maxfiylik

Memory'ga PII **hech qachon** yozilmaydi: yozishdan oldin javob `redact()`dan o'tgan bo'ladi. Saqlanadigan narsa — agregat raqamlar, endpoint ishonchliligi, trendlar.

---

## 8. A2A — agentlar bir-biri bilan gaplashishi

### 8.1 Envelope

```json
{
  "id": "msg_<uuid>",
  "type": "request",
  "from": "signal",
  "to": "campus",
  "capability": "branch.retention",
  "input": { "branchId": "..." },
  "depth": 1,
  "correlationId": "corr_<uuid>",
  "delegationId": "dlg_<uuid>",
  "sentAt": "...",
  "signature": "ed25519(sender private key)"
}
```

### 8.2 Uch himoya

1. **Manifest ruxsati** — agent faqat o'z manifestidagi `a2a.calls`da yozilgan capability'ni so'ray oladi. Boshqa hamma narsa `blocked`.
2. **Attenuatsiya** — target agent ota delegatsiyani emas, o'ziga kesilgan yangi grantni oladi (`permissions = ota ∩ target manifest`). Shu sababli bola agent ota vakolatidan oshib ketolmaydi.
3. **Chuqurlik** — `a2aDepth > 3` (`A2A-1`) bilan bloklanadi; loop va amplifikatsiya mumkin emas.

### 8.3 Discovery

`registry.discover(capability)` agentlarni **capability balli** (EWMA) bo'yicha tartiblaydi. Ya'ni bir agent ishonchsiz ishlay boshlasa, A2A router boshqa (agar mavjud bo'lsa) agentni tanlaydi. Bu — self-improvement'ning routing'dagi ko'rinishi.

### 8.4 Ruxsat etilgan grafik (ataylab tor)

| Kim → Kim | Capability | Nega ruxsat |
|---|---|---|
| `signal` → `campus` | `branch.retention` | admin ham, bm ham `branch.retention`ga haqli |
| `campus` → `signal` | `growth.churn` | bm `growth.churn`ga haqli |
| `ledger` → `atlas` | `analytics.finance_health` | financeManager shu analytics endpointga haqli |
| `oracle` → `atlas` | `analytics.student_performance` | mentor shu endpointga haqli |
| `guardian` → `campus` | `branch.retention` | **bloklangan** — ota-onada bunday ruxsat yo'q |

Demo chiqishi:

```
signal → branch.retention   routedTo=campus  status=completed
guardian → branch.retention  manifest does not allow this A2A call
```

Bu yerda "hamma hamma bilan gaplashadi" modeli ataylab rad etilgan: A2A — imtiyoz, huquq emas.

### 8.5 Transcript

Har bir request/response `.aios/a2a.ndjson` ga yoziladi: `from`, `to`, `capability`, `status`, `taskId`, `correlationId`, `score`. Insident tekshiruvida zanjirni qayta qurish mumkin.

---

## 9. Self-improvement — o'zini yaxshilash

Bu bo'limda "AI o'zini o'zi o'rgatadi" degan da'vo yo'q. Bor narsa — **o'lchanadigan, audit qilinadigan va inson tasdig'ini talab qiladigan** halqa.

### 9.1 Run balli

```
score = successRatio − latencyPenalty − denialPenalty
successRatio   = muvaffaqiyatli endpointlar / jami endpointlar
latencyPenalty = min(0.2, max(0, (latency−4s)/20s))
denialPenalty  = min(0.3, denials × 0.05)
```

### 9.2 Nimani o'rganadi

| Signal | Qanday | Natija |
|---|---|---|
| **Ishonchlilik** | har endpoint natijasi | `endpoint.reliability.<path>` semantik fakti |
| **Bo'shliq** | backend 403/404 takrorlansa | `manifest-review` taklifi (rol/ruxsatni tekshirish) |
| **Siyosat** | ABAC deny takrorlansa | `policy-review` taklifi (qoida yoki delegatsiya hajmi) |
| **Trend** | oldingi run bilan bir xil metrika >20% o'zgarsa | `trend.*` fakti (`up`/`down` tegi) |
| **Routing** | capability balli EWMA (0.7 eski + 0.3 yangi) | A2A discovery tartibi |

### 9.3 Inson tasdig'i

`proposals[]` faqat **taklif** beradi:

```
{ kind: 'policy-review' | 'manifest-review', message: '...', requiresHumanApproval: true }
```

Hech bir siyosat, manifest yoki ruxsat avtomatik o'zgarmaydi. Bu — self-improvement bilan self-escalation o'rtasidagi chegara. Oylik `review()` ishonchni decay qiladi va yangilangan takliflar paketini beradi.

---

## 10. Agentlar ro'yxati (API'dan kelib chiqqan holda)

Agentlar API'dagi **rol kabinetlari** va **analitika endpointlari** asosida ajratildi. Har bir agent o'z MARS roli bilan kiradi; 9 agent 8 xil rol oynaydi (`cmo` va `campus` `bm` rolini baham ko'radi). Ruxsat capability darajasida kesilgani uchun bitta agentning tokeni ikkinchisining vakolatini bermaydi.

| # | Agent | Vazifa | MARS roli | Capability | Endpoint |
|---:|---|---|---|---:|---:|
| 1 | **Atlas** | Analitika, BI, filial salomatligi | `mcpAnalytics` | 5 | 6 |
| 2 | **Campus** | Filial operatsiyalari: guruh, xona, jadval, davomat | `bm` | 8 | 20 |
| 3 | **CMO** | Marketing: lid oqimi, talab, voronka, auditoriya xavfi | `bm` | 4 | 9 |
| 4 | **Signal** | O'sish: lid navbati, talab, churn | `admin` | 4 | 7 |
| 5 | **Ledger** | Moliya: tushum, xarajat, oylik, qarzdorlik | `financeManager` | 5 | 8 |
| 6 | **Oracle** | Mentor yordami: guruh, davomat, uy vazifasi | `mentor` | 6 | 11 |
| 7 | **Guardian** | Ota-ona va o'quvchi muvaffaqiyati | `parent` | 4 | 9 |
| 8 | **Navigator** | Tutor reyestri va bronlar | `tutor` | 3 | 5 |
| 9 | **Intern Coach** | Amaliyotchi rivojlanishi | `intern` | 3 | 8 |

> Quyidagi jadvallar `node scripts/generate-agent-docs.js` bilan manifestlardan avtomatik generatsiya qilinadi — qo'lda yozilmaydi, shuning uchun kod bilan farq qilolmaydi.

<!-- AGENT_TABLES -->

## 11. Endpoint → agent matritsasi

Bitta endpoint bir nechta agent tomonidan ishlatilishi mumkin (masalan `/api/branch/overview` — Campus va Signal). Bu ataylab: har bir agent o'z vakolati doirasida bir xil haqiqat manbasini o'qiydi.

<!-- ENDPOINT_MATRIX -->

---

## 12. Tekshiruvni qanday takrorlash mumkin

```bash
cd mars-aios
npm run verify        # statik (backend routerlari) + live (404-test)
npm test              # kernel testlari (10 ta)
npm run demo          # RBAC / ABAC / State / Memory / A2A simulyatsiyasi
npm run agents        # agentlar, rollar, pasportlar
```

Kutilgan natija:

```
A) STATIK: ✓ Barcha e'lon qilingan endpointlar routerda mavjud
B) LIVE:   ✓ 67/67 mavjud
# tests 10
# pass 10
# fail 0
```

To'liq jadval: [`docs/API-ENDPOINT-AUDIT.md`](API-ENDPOINT-AUDIT.md). Statik snapshot: [`docs/api-surface.json`](api-surface.json) (`MARS_BACKEND_DIR=../mars-backend node scripts/export-api-surface.js` bilan yangilanadi).

### Real (autentifikatsiyalangan) run

Repo'da hech qanday parol yo'q. Tekshiruvchi o'z muhitida:

```bash
# .aios/credentials.json yoki AIOS_CREDENTIALS
{"bm":{"identifier":"9989...","password":"..."},
 "mentor":{"identifier":"...","password":"..."},
 "parent":{"identifier":"...","password":"..."},
 "financeManager":{"identifier":"...","password":"..."},
 "mcpAnalytics":{"name":"aios-service","password":"..."}}

npm run run -- campus branch.overview --branch=<branchId> --month=2026-11
```

Chiqishda har bir raqamning manbasi (endpoint, query, HTTP status, vaqt, PII mask soni) ko'rsatiladi.

---

## 13. API imkoniyatlari auditi: nima yetadi, nima yetmaydi

Bu — topshiriqning "API imkoniyati shu tizimni qurishga yetadimi?" savoliga ochiq javob.

| Ehtiyoj | API holati | Dalil / cheklov | AIOS yechimi |
|---|---|---|---|
| Odam identity | ✅ to'liq | login, refresh, logout, `/auth/me`, sessiyalar | `resolveHuman()` |
| Agent identity | ❌ yo'q | API'da agent tushunchasi yo'q | Ed25519 pasport + DID |
| RBAC | ✅ to'liq | routerlarda `authorize(...)`, 12 rol | capability RBAC, API bilan tekislangan |
| ABAC | ⚠️ qisman | backend faqat rol + filial scope biladi; vaqt/maqsad/egalik atributlari yo'q | 12 siyosatli deny-overrides dvigateli |
| State | ❌ yo'q | API CRUD holatlarni beradi, agent ish holatini emas | FSM + journal + resume |
| Memory | ❌ yo'q | API tarixni so'rov bilan beradi, xulosa saqlamaydi | 3 qatlamli memory |
| A2A | ❌ yo'q | API'da agentlararo protokol yo'q | imzolangan envelope + discovery |
| Filial analitikasi | ✅ to'liq | 5 ta `/api/ai/analytics/*` | Atlas |
| Moliya (read) | ✅ to'liq | overview, debtors, expenses, salaries, owner | Ledger |
| Filial operatsiyalari | ✅ to'liq | 20+ endpoint | Campus |
| Mentor kabineti | ✅ to'liq | 11 endpoint | Oracle |
| Ota-ona kabineti | ✅ to'liq (read) | 9 endpoint | Guardian |
| Tutor bronlari | ✅ to'liq | tutors, my, workspace | Navigator |
| Intern kabineti | ✅ to'liq | 8 endpoint | Intern Coach |
| **Lidlar / manba** | ⚠️ qisman | `waitlist` bor, lekin **kanal/UTM/source maydoni yo'q**; alohida `leads` endpointi yo'q | Signal waitlist + students + demand ishlatadi; kanal kesimini **to'qimaydi** |
| **CAC** | ⚠️ qisman | `expense.category='marketing'` bor, lekin **kanal darajasidagi xarajat yo'q** | CAC faqat filial/oy darajasida: marketing xarajati / yangi to'lovchilar |
| **NPS / sharhlar** | ❌ yo'q | ota-ona portalida feedback endpointi yo'q; NPS modeli yo'q | NPS hisoblanmaydi; churn/davomat/refund bilvosita signal |
| **SMM qamrovi / ER** | ❌ yo'q | Instagram/Telegram/YouTube metrikalari API'da yo'q | content-pulse ushbu API bilan qurilmaydi |
| Rate limiting | ❌ yo'q | kodda token-bucket yo'q | klientda ketma-ketlik; keyingi qadam |
| OpenAPI qamrovi | ⚠️ ~60% | `docs/MCP-STRATEGIYA.md`: 194 operation / ~323 handler | audit router kodidan oladi |

**Xulosa:** API filial operatsiyalari, moliya, akademik va rol kabinetlari uchun **to'liq yetadi** — shu sababli 9 agentning 7 tasi to'liq real ma'lumotda ishlaydi. Marketingning ikki ko'rsatkichi (kanal CAC, NPS) API'da manbaga ega emas; AIOS ularni **hisoblamaydi va to'qimaydi**, o'rniga "manba yo'q" deb qaytaradi. Bu — "to'qilgan endpoint = 0" talabining mantiqiy davomi: **to'qilgan raqam ham 0**.

---

## 14. Xavfsizlik va muvofiqlik

| Nazorat | Amalga oshirilishi |
|---|---|
| Faqat o'qish | manifest validator + API klient (GET only) + ABAC `RO-1` |
| Endpoint allowlist | `MarsApiClient` faqat manifestlardan yig'ilgan 67 path'ni qabul qiladi; ixtiyoriy URL rad etiladi (test 10) |
| Prompt injection | model/agent ixtiyoriy URL yoki metod taklif qila olmaydi; faqat capability ID + deklarativ input |
| Filial izolyatsiyasi | `BR-1` + backend `req.branchId` |
| Least privilege | capability-darajali ruxsat; A2A attenuatsiya |
| PII | `redact()` har javobda; raw rejim `PII-1` bilan taqiqlangan; memory'ga PII yozilmaydi |
| Sir saqlash | `.aios/` gitignore; token javob/jurnalda yo'q; repo'da parol yo'q |
| Audit | `journal.ndjson` (har o'tish), `a2a.ndjson` (har xabar), citation (har raqam) |
| Vaqt chegarasi | delegatsiya TTL + `TIME-1/2` |
| Imzo | pasport va delegatsiya Ed25519; A2A envelope imzolanadi |

---

## 15. Repo tuzilishi

```
mars-aios/
├── AIOS.md                        ← shu hujjat
├── README.md
├── package.json                   (0 tashqi dependency, Node ≥ 20)
├── src/
│   ├── cli.js                     agents / demo / run / report / verify
│   ├── config.js
│   ├── api/marsClient.js          GET-only + allowlist
│   ├── agents/
│   │   ├── registry.js            manifest → pasport, discovery
│   │   └── manifests/*.agent.json 9 agent, 67 endpoint
│   ├── identity/
│   │   ├── identity.js            pasport, delegatsiya, attenuatsiya
│   │   ├── humans.js              MARS'dan odam identity
│   │   └── tokenVault.js          login/refresh, token xotirada
│   ├── policy/
│   │   ├── rbac.js                rol → capability
│   │   ├── abac.js                12 siyosat, deny-overrides
│   │   └── pii.js                 mask/drop
│   ├── kernel/
│   │   ├── runtime.js             guard pipeline
│   │   ├── state.js               FSM + journal
│   │   ├── memory.js              working/episodic/semantic
│   │   ├── a2a.js                 envelope, discovery, transcript
│   │   ├── improvement.js         score, trend, taklif
│   │   └── system.js              wiring
│   └── lib/                       http, crypto, canonical JSON
├── scripts/
│   ├── verify-endpoints.js        statik + live audit
│   ├── export-api-surface.js      routerlardan snapshot
│   ├── generate-agent-docs.js     jadvallar generatori
│   └── lib/apiSurface.js          mount xaritasi + parser
├── tests/kernel.test.js           10 test
└── docs/
    ├── API-ENDPOINT-AUDIT.md      to'liq audit jadvali
    ├── api-surface.json           413 route snapshot
    ├── agent-endpoint-tables.md   agent → endpoint
    └── endpoint-agent-matrix.md   endpoint → agent
```

---

## 16. Cheklovlar va keyingi qadamlar

1. **Autentifikatsiyalangan E2E run repo'da yo'q** — parollar saqlanmaydi. Tekshiruvchi credential bergach `npm run run` real ma'lumot qaytaradi; buni yashirmayman.
2. **Fayl-asosli persistence** — `state.json` / `memory.json` bitta instans uchun. Ko'p instans uchun Redis/Mongo kerak; interfeys shunga tayyor.
3. **Concurrency lock yo'q** — bir vaqtda ikki run bir xil taskni olmasligi uchun keyingi bosqichda lock qo'shiladi.
4. **Rate limiting yo'q** — hozir ketma-ket va 25 ms pauza; backend himoyasini takrorlamaslik uchun klientda token-bucket qo'shiladi.
5. **Delegatsiya kernel kaliti bilan** — MARS foydalanuvchi shaxsiy kalitini bermaydi; kelajakda WebAuthn/passkey bilan inson imzosi qo'shiladi.
6. **`ceo` / `superadmin` login qilolmaydi** — backend `roleConfig`da yo'q; API jamoasiga xabar berish kerak.
7. **Marketing ko'rsatkichlari** — kanal CAC va NPS uchun API'da manba yo'q; kerak bo'lsa, avval backend'ga `lead.source`, `campaign`, `feedback/NPS` modellari qo'shilishi shart. AIOS bu raqamlarni to'qimaydi.
8. **Write amallar** — ataylab yo'q. Kelajakda `dryRun + inson tasdig'i + idempotencyKey` bilan alohida `mcpWriter` roli orqali ochiladi.

---

## 17. Topshiriq talablari → isbot (yakuniy jadval)

| Talab | Fayl | Tekshiruv |
|---|---|---|
| API real va ishlaydi | — | `/api/health` 200, db connected |
| Endpoint to'qilmagan | `docs/api-surface.json` | statik 67/67, live 67/67 |
| Har agent o'z endpointlarini sanaydi | `src/agents/manifests/*.json` | `npm run agents`, 10–11-bo'limlar |
| RBAC | `src/policy/rbac.js` | test 3, demo 1-jadval |
| ABAC | `src/policy/abac.js` | test 4, demo 2-jadval (12 ssenariy) |
| Identity | `src/identity/identity.js` | test 1–2 |
| State | `src/kernel/state.js` | test 5 |
| Memory | `src/kernel/memory.js` | test 6 |
| A2A | `src/kernel/a2a.js` | test 8 |
| Self-improvement | `src/kernel/improvement.js` | 9-bo'lim, `npm run report` |
| Faqat o'qish | `src/api/marsClient.js` | test 10, `RO-1` |

**Yakuniy natija:** 9 agent, 42 capability, 67 real endpoint, 0 to'qilgan endpoint, 10/10 test, 12 ABAC siyosati.
