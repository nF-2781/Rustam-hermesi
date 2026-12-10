# YB-3110 — HR topshirig'i hisoboti

**Rol:** HR — `mars-hr`
**Sana:** 10.12.2026
**Holat:** 4 bandning hammasi qurildi. O'qish zanjiri jonli backend'da sinaldi.
Hisob yaratish (yozuv) prod'ga ta'sir qilgani uchun hali sinalmagan.

---

## 1. Topshiriq va bajarilishi

| # | Topshiriq bandi | Holat | Qayerda |
|---|---|---|---|
| 1 | Hodim qo'shish, ma'lumot to'liq bo'lmasa savol beradi | ✅ qurildi, o'qishda sinaldi | `mcp-servers/mars_lms/hr_tools.py` → `hr_staff_account_intake` |
| 2 | HR bo'limining agent va sub-agentlari | ✅ 1 agent + 3 sub-agent | `agents/c-level/07-hr/` |
| 3 | LMS bo'limidagi qaysi MCP'lar | ✅ 4 yangi HR tool, jami 48 | `hr_tools.py`, `scoped_client.py` |
| 4 | Skill | ✅ yozildi | `skills/mars-hr-operations/SKILL.md` |

---

## 2. Hodim qo'shish (1-band)

### 2.1 Qaysi API ishlatiladi

Manba: `https://mars-backend-six.vercel.app/api-docs.json` (218 path). Batafsil:
`docs/yb-3110/3-hr-api-context.md`.

| Amal | Endpoint |
|---|---|
| Ro'yxat o'qish | `GET /api/branch/staff-accounts` |
| Hisob yaratish | `POST /api/branch/staff-accounts` |
| Faol/nofaol qilish | `PATCH /api/branch/staff-accounts/{role}/{id}` |
| Moliya xodimi | `POST /api/finance/staff` |

### 2.2 To'rt tool

| Tool | Nima qiladi | Yozadimi |
|---|---|---|
| `hr_staff_accounts` | Barcha xodim akkauntlari, rol bo'yicha sanog'i | Yo'q |
| `hr_staff_account_intake` | Qoralamani tekshiradi, yetishmagan maydonlarni qaytaradi | Yo'q |
| `hr_staff_account_create` | Bitta hisob yaratadi | Ha — faqat `confirm=True` bilan |
| `hr_staff_account_set_active` | Hisobni o'chiradi yoki qayta yoqadi | Ha — faqat `confirm=True` bilan |

Rollar: `mentor`, `tutor`, `bm`, `intern`. Moliya rollari (`financeManager`,
`bugalter`) bu tool'ga kirmaydi — ular alohida `POST /api/finance/staff` orqali.

### 2.3 Savol berish qoidasi

`hr_staff_account_intake` avval tekshiradi, keyin yozadi. Maydon yetishmasa
`missing_fields` ro'yxatini qaytaradi va **hech narsa yozmaydi**.

Jonli natija (test mentor: email yo'q, parol yo'q):

```
hr_staff_account_intake -> isError=False
"Qoralama tekshirildi; hech narsa yozilmadi"
"Yozilmadi: ma'lumot to'liq emas. Barcha yetishmayotgan ..."
```

Parolni server o'zi yaratadi va faqat bir marta qaytaradi. Chatga parol yozilmaydi,
javobda maskalanadi.

### 2.4 Xavfsizlik

- Yozuv faqat `confirm=True` bilan ishlaydi. Usiz tool faqat qoralama qaytaradi.
- O'chirish ham `confirm=True` talab qiladi.
- Chat, log va git'ga token ham, parol ham chiqmaydi.

---

## 3. Agent va sub-agentlar (2-band)

### 3.1 HR agenti — `mars-hr`

| Parametr | Qiymat |
|---|---|
| Profil | `profiles/mars-hr/` |
| Tool soni | 13 |
| Sub-agent | 3 |
| SOUL hajmi | 15 695 belgi (limit 18 000) |

Tool'lar: `lms_login`, `lms_context`, `mentor_workload_analysis`, `get_room_plan`,
`list_groups`, `login`, `mentors`, `curriculum`, `hr_staff_accounts`,
`hr_staff_account_intake`, `hr_staff_account_create`, `hr_staff_account_set_active`,
`c_level_delegation_plan`.

### 3.2 Sub-agentlar

| # | Sub-agent | Vazifasi |
|---|---|---|
| 01 | `workforce-capacity-analyst` | Mentor yuklamasi, xona va guruh sig'imi |
| 02 | `staff-onboarding-officer` | Yangi hodimni qabul qilish: savol → qoralama → yaratish |
| 03 | `staff-record-auditor` | Mavjud yozuvlarni tekshirish, xato maydonlarni topish |

02 va 03 — yangi. Har birida `soul.md` va `agents.md` bor.
`registry.json` da HR bo'yicha jami 12 specialist yozuvi.

---

## 4. LMS MCP'lari (3-band)

`mcp-servers/mars_lms` serveri: **44 → 48 tool**.

| Fayl | O'zgarish |
|---|---|
| `hr_tools.py` | Yangi — 4 HR tool |
| `scoped_client.py` | `post()` va `patch()` qo'shildi |
| `profile_tools.py` | `register_hr_tools()` ulandi |

Yangi paketlar kerak bo'lmadi: mavjud FastMCP va `httpx` ishlatildi.

---

## 5. Skill (4-band)

`skills/mars-hr-operations/SKILL.md` — HR agenti uchun ish tartibi:
hodim qo'shish zanjiri, savol berish qoidasi, tekshirish, xatolarni qaytarish.

---

## 6. Tekshiruv natijalari

| Tekshiruv | Buyruq | Natija |
|---|---|---|
| Testlar | `python -m unittest discover -s . -p "test_*.py"` | **67 test OK** |
| Profillar | `python agents/install.py all --check` | **14/14 OK** |
| MCP ulanish | `hermes.bat mcp test mars_lms` | **✓ Connected, 48 tool** |
| HR profili | `hermes.bat -p mars-hr mcp test mars_lms` | **✓ Connected, 48 tool** |

Tool soni yangilangan testlar: `test_client.py`, `tests/test_agent_workflows.py`,
`tests/test_coo_workflows.py`, `tests/test_hierarchy_tools.py`.

### 6.1 Jonli backend (haqiqiy stdio orqali)

Server Hermes kabi stdio orqali ishga tushirildi:

| Chaqiruv | Natija |
|---|---|
| `login` | `isError=False`, `role: admin`, `POST /api/auth/login → 200` |
| `hr_staff_account_intake` | Savol qaytardi, yozmadi |
| `hr_staff_accounts` | 16 xodim: 8 mentor, 4 tutor, 2 bm, 2 intern |

---

## 7. Hali qilinmagan

| # | Nima | Sabab |
|---|---|---|
| 1 | Hisob yaratishni prod'da sinash | Prod'ga yozadi; ruxsat kerak |
| 2 | `mars-hr` bilan jonli suhbat | `.env` da `OPENROUTER_API_KEY` yo'q |
| 3 | O'zgarishlarni commit qilish | Foydalanuvchi so'ramagan |

### 7.1 Yozuvni sinash rejasi

1. `hr_staff_account_intake` — qoralama tekshirish.
2. `hr_staff_account_create(confirm=True)` — test telefon va email bilan.
3. `hr_staff_accounts` — hisob paydo bo'lganini ko'rish.
4. `hr_staff_account_set_active(is_active=false, confirm=True)` — tozalash.

---

## 8. O'zgargan fayllar

**Yangi:** `mcp-servers/mars_lms/hr_tools.py`, `skills/mars-hr-operations/SKILL.md`,
`docs/yb-3110/3-hr-api-context.md`, bu hisobot,
`agents/c-level/07-hr/sub-agents/02-staff-onboarding-officer/{soul.md,agents.md}`,
`agents/c-level/07-hr/sub-agents/03-staff-record-auditor/{soul.md,agents.md}`.

**Tahrirlangan:** `scoped_client.py`, `profile_tools.py`, `agents/c-level/registry.json`,
`agents/c-level/07-hr/agents.md`, `mcp-servers/README.md`, `mcp-servers/mars_lms/README.md`,
`test_client.py`, 3 test fayli, `profiles/mars-hr/*`, `profiles/mars-ceo/config.yaml`.

`C:\Users\user\Desktop\LMSS` da hech qanday fayl o'zgartirilmadi.
