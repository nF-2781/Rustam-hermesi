# HR recruitment — test conversation transcript

Generated: 2026-12-12T15:10:29+00:00  |  Test mode: yes

> Real run of `mcp-servers/mars_hr` workflow code. No MARS production system was called.

**Chilonzor filial manageri** (`branch_manager`)

Chilonzorga 2 ta mentor kerak.

**HR Manager (mars-hr)** (`hr_manager`)

So'rovni tushundim: Mentor, Chilonzor filiali, 2 xodim. Talablar berilmagan — ularni o'zim to'qimayman.
Aniqlashtirish kerak: Talablar ro'yxati bo'sh bo'lmasligi kerak.

**Chilonzor filial manageri** (`branch_manager`)

Talablar: o'zbek tilini erkin bilish; o'quv markazida kamida 1 yil tajriba; dars jadvaliga moslashuvchanlik. Ish turi: to'liq kun. Maosh ko'rsatilmaydi.

**HR Manager (mars-hr)** (`hr_manager`)

Vakansiya kartasi yaratildi.
Vacancy ID: VAC-TEST-20261212-0001
Position: Mentor
Branch: Chilonzor (B-TEST-CHILONZOR, test fixture)
Required count: 2
Salary range: Not specified
Status: APPROVED → AI-Recruiter ga topshirildi.

**AI-Recruiter** (`ai_recruiter`)

Vakansiya asosida e'lon tayyorlandi.
O'zbekcha: 15 qator
Ruscha: 15 qator
Faktlar mosligi: True ['count', 'position', 'branch', 'salary', 'no_phone', 'no_discrimination']
Maosh e'longa kiritildimi: False

**AI-Recruiter** (`ai_recruiter`)

TEST Telegram guruhiga yuborish BLOKLANDI.
Sabab: CONFIG_MISSING — Telegram konfiguratsiyasi yo'q: MARS_TG_BOT_TOKEN, MARS_TG_TEST_CHAT_ID
Guruh ID yoki bot tokeni to'qilmadi. Sozlama kutilmoqda.

**HR Manager (mars-hr)** (`hr_manager`)

Yakuniy holat: ANNOUNCEMENT_READY (e'lon tayyor, publication bloklangan). Haqiqiy Telegram yuborilishi egasi TEST guruhini tasdiqlagach bajariladi.

## Telegram configuration

- configured: `False`
- missing: `MARS_TG_BOT_TOKEN, MARS_TG_TEST_CHAT_ID`
- result: `CONFIG_MISSING` — Telegram konfiguratsiyasi yo'q: MARS_TG_BOT_TOKEN, MARS_TG_TEST_CHAT_ID

## Offline mock gate check

- result: `PUBLISHED`
- message_id: `901`
- duplicate attempt: `DUPLICATE_PUBLICATION`
