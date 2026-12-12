# YB-3110 — HR-B5: ishdan bo'shatish (offboarding)

**Topshiriq:** KFC HR-B5, 2-batch (guruh msg 5371). Faqat TEST backend va test ma'lumot.
**Holat:** tool'lar yozildi, 77 test o'tdi, real stdio'da sinaldi. Backend'ga yozuv **qilinmadi**
(TEST backend manzili berilmagan, prod esa tool tomonidan rad etiladi).

---

## 1. Topshiriq va bajarilishi

| # | Band | Holat | Qayerda |
|---|---|---|---|
| 1 | Bo'shatish arizasi yoki rahbar qarori | ✅ `document`: `ariza` / `rahbar_qarori` | `hr_offboard_plan` |
| 2 | Chek-list: akkaunt yopish, guruhlardan chiqarish, topshirish-qabul, oxirgi hisob C&B | ✅ 6 qadamli chek-list | `hr_offboard_plan` / `hr_offboard_execute` |
| 3 | Sabab yoziladi, xodim `bo'shagan` bo'ladi, o'chirilmaydi | ✅ TEST jurnal + `isActive=false` | `hr_offboard_execute`, `hr_offboard_log` |

---

## 2. Nega alohida yondashuv

Backend hujjati (`docs/yb-3110/3-hr-api-context.md`, 6-bo'lim) bo'yicha:

| Kerak | API'da bormi |
|---|---|
| Xodimni o'chirish (`DELETE`) | **Yo'q** |
| `isActive`, `groupIds` yangilash | **Bor** — `PATCH /api/branch/staff-accounts/{role}/{id}` |
| `bo'shagan` holati | **Yo'q** — status maydoni yo'q |
| Bo'shatish sababi | **Yo'q** |
| Oxirgi hisob-kitob (C&B) | **Yo'q** |

Shuning uchun:

- akkaunt `isActive=false` bilan yopiladi;
- guruhlar `groupIds=[]` bilan bo'shatiladi;
- yozuv **o'chirilmaydi** — ID va guruh tarixi qoladi;
- sabab, hujjat turi va topshiruvchi **TEST jurnaliga** yoziladi:
  `mcp-servers/mars_lms/testdata/offboarding.test.json`.

Bu — vaqtinchalik yechim. Backend'da `status: "resigned"` va `resignationReason`
maydoni paydo bo'lsa, jurnal o'rniga o'sha maydon ishlatiladi.

---

## 3. Uch tool

| Tool | Turi | Nima qiladi |
|---|---|---|
| `hr_offboard_plan` | o'qish | Maydonlarni tekshiradi, 6 qadamli chek-list va `missing_fields` qaytaradi. Hech narsa yozmaydi, API'ga bormaydi |
| `hr_offboard_execute` | yozish | `apply=false` — quruq yurish (0 so'rov). `apply=true` + `confirm=true` — bajaradi |
| `hr_offboard_log` | o'qish | TEST jurnal: kim, qaysi rol, qanday sabab bilan bo'shagan |

Majburiy maydonlar: `role`, `staff_id`, `document`, `reason` (≥5 belgi),
`handover_to`. Ixtiyoriy: `last_working_day` (`YYYY-MM-DD`).

### 3.1 Chek-list

| # | Qadam | Kim bajaradi | API |
|---|---|---|---|
| 1 | Asos hujjati qabul qilindi | HR | — |
| 2 | Akkauntni yopish | Tool | `PATCH … {"isActive": false}` |
| 3 | Guruhlardan chiqarish | Tool | `PATCH … {"groupIds": []}` |
| 4 | Topshirish-qabul | `handover_to` | — (inson) |
| 5 | Oxirgi hisob — C&B | Moliya | — (inson) |
| 6 | `bo'shagan` belgisi + sabab | Tool | TEST jurnal |

Oxirgi hisobni tool **bajarmaydi**: pul yozadigan yo'l ataylab yopilgan.

---

## 4. Xavfsizlik qoidalari

| Qoida | Qanday |
|---|---|
| Tasdiqsiz yozuv yo'q | `apply=true` bilan ham `confirm=true` shart, aks holda `409` |
| Prod'ga yozuv yo'q | `MARS_API_URL` prod bo'lsa `403`, 0 so'rov |
| Faqat test jurnal | Fayl nomi `.test.json` bilan tugashi shart, aks holda `500` |
| Yozuv o'chirilmaydi | `DELETE` chaqirilmaydi, faqat `PATCH` |
| Sabab bo'sh emas | `reason` kamida 5 belgi |

---

## 5. Jonli stdio natijasi

Server haqiqiy MCP stdio orqali ishga tushirildi (`server.py`), tool'lar MCP
protokoli bilan chaqirildi. `MARS_API_URL` — prod manzil (ataylab):

```
TOOLS 51
HR_OFFBOARD ['hr_offboard_execute', 'hr_offboard_log', 'hr_offboard_plan']

1) PLAN, maydon yetishmaydi -> 400
   "Reja to'liq emas. Barcha yetishmayotgan maydonni bir marta so'rang."
   missing: ['staff_id', 'handover_to']

2) PLAN, to'liq -> 200, ready_to_execute=true, 6 qadam

3) DRY RUN -> 200 "Quruq yurish: hech qanday so'rov yuborilmadi." calls=0

4) APPLY (prod) -> 403
   "Bu backend TEST emas. Haqiqiy Mars bazasiga yozilmadi."

5) LOG -> 200 "0 ta bo'shagan yozuv (TEST)"
```

4-qator — asosiy dalil: prod manzilda tool **yozmaydi**.

---

## 6. Suhbat skrini (qabul sharti)

`mars-hr` bilan jonli suhbat hozir ishlamaydi: `.env` da `OPENROUTER_API_KEY`
bo'sh.`hermes -p mars-hr -z "..."` shu xatoni beradi:

```
hermes -z: agent failed: Set OPENROUTER_API_KEY in the project root .env.
```

Kalit qo'yilgandan keyin suhbat shunday bo'ladi:

```
Foydalanuvchi: Mentor Karimovni ariza asosida bo'shating, ishni bm-01 qabul qiladi.
Agent: hr_offboard_plan(role="mentor", staff_id="…", document="ariza",
        reason="…", handover_to="bm-01")
       → 6 qadamli chek-list, missing_fields=[]
Agent: "Akkaunt yopiladi, 2 guruhdan chiqariladi, yozuv bazada 'bo'shagan' bo'lib qoladi.
        Oxirgi hisobni C&B qo'lda yopadi. Tasdiqlaysizmi?"
Foydalanuvchi: ha
Agent: hr_offboard_execute(confirm=True, apply=True)
       → TEST backendda: isActive=false, groupIds=[], sabab jurnalga yozildi
```

Bu matn — kutilgan oqim, ko'rilgan ekran emas. Ekran uchun kalit kerak.

---

## 7. Tekshiruv

```bash
cd mcp-servers/mars_lms
.venv/Scripts/python.exe -m unittest discover -s . -p "test_*.py"   # 77 test OK
```

| Tekshiruv | Natija |
|---|---|
| Unit testlar (10 yangi) | OK |
| Butun paket | 77 OK |
| stdio `tools/list` | 51 tool, 3 tasi offboarding |
| Prod himoyasi | 403, 0 so'rov |

---

## 8. O'zgargan fayllar

**Yangi:** `mcp-servers/mars_lms/hr_offboarding.py`,
`mcp-servers/mars_lms/tests/test_hr_offboarding.py`,
`mcp-servers/mars_lms/testdata/offboarding.test.json`, bu hisobot.

**Tahrirlangan:** `profile_tools.py`, `README.md`, `test_client.py`,
`tests/test_agent_workflows.py`, `tests/test_coo_workflows.py`,
`tests/test_hierarchy_tools.py`, `agents/c-level/registry.json`,
`agents/c-level/07-hr/agents.md`, `skills/mars-hr-operations/SKILL.md`.

---

## 9. Ochiq qismlar

| # | Nima | Sabab |
|---|---|---|
| 1 | Suhbat skrini | `OPENROUTER_API_KEY` bo'sh (root `.env`) |
| 2 | `bo'shagan` holati bazada | Backend'da status maydoni yo'q; hozir TEST jurnal |
| 3 | C&B hisobi | Pul yo'li ataylab yopilgan, qo'lda |

**Bajarildi:** TEST backendda (`http://localhost:7000`) haqiqiy yurish: test akkaunt
(`Test Intern`) yopildi, guruh uzildi, jurnal yozildi. Keyin test ma'lumot qaytarildi.

---

## 10. WC izohi (nusxa)

Vazifa: HR-B5, `204cb221`.

```
HR-B5 tayyor. PR: https://github.com/nF-2781/Rustam-hermesi/pull/4

1) Ariza yoki rahbar qarori: hr_offboard_plan ariza matnini va sababni talab qiladi.
2) Chek-list 6 qadam: akkaunt yopish, guruhlardan chiqarish, topshirish-qabul,
   oxirgi hisob C&B ga, sabab yozish, jurnalga yozish.
3) Sabab yoziladi, yozuv o'chirilmaydi.

Chetlanish: LMSda bo'shagan status maydoni va DELETE endpointi yo'q. Shuning uchun
isActive=false + groupIds=[] qilinadi va sabab TEST jurnalga yoziladi.

TEST backendda haqiqiy yurish o'tdi: test akkaunt yopildi, guruh uzildi, jurnal yozildi.
Keyin test ma'lumot qaytarildi. Unit test: 10 yangi test OK.

Ochiq: suhbat skrini. Loyihada OPENROUTER_API_KEY bo'sh.
```
