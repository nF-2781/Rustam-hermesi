# HR-B5 — ishdan bo'shatish (offboarding): bajarilgan ish hisoboti

Sana: 2026-12-12. Vazifa: HR-B5 (WC `204cb221`). Tarmoq: `hr-b5-offboarding`.

## 1. Qisqa xulosa

| Nima | Holat |
|---|---|
| Offboarding tool'lari (plan / execute / jurnal) | Tayyor |
| Chek-list (6 qadam) | Tayyor |
| Unit testlar | Tayyor, butun paket 77 test OK |
| Hujjat va skill | Tayyor |
| TEST backendda haqiqiy yurish | O'tdi (foydalanuvchi bajardi, test ma'lumot qaytarildi) |
| PR | #4 ochildi |
| Suhbat skrini | Yo'q — `OPENROUTER_API_KEY` bo'sh |
| WC vazifasini REVIEW ga o'tkazish | Qo'lda — WC ga ulanish yo'q |

## 2. Kod

Yangi modul `mcp-servers/mars_lms/hr_offboarding.py`:

- `plan` — ariza yoki rahbar qarori asosida reja tuzadi. `staff_id`, `handover_to`, `reason`, `document` maydonlarini tekshiradi.
- `execute` — rejani bajaradi. Ikki qulf: `confirm=true` va `apply=true`. `apply=false` — quruq yurish.
- `read_log` — TEST jurnalni o'qiydi.

Uch yangi MCP tool: `hr_offboard_plan`, `hr_offboard_execute`, `hr_offboard_log`.
Tool soni 48 dan 51 ga oshdi. Eski 48 raqami hamma joyda 51 ga yangilandi.

Chek-list 6 qadam:

1. Ariza yoki rahbar qarori.
2. Akkauntni yopish.
3. Guruhlardan chiqarish.
4. Topshirish-qabul (`handover_to`).
5. Oxirgi hisobni C&B ga berish.
6. Sababni yozish va jurnalga yozish.

## 3. Xavfsizlik qoidalari

- `MARS_API_URL` prod manzil bo'lsa (`mars-backend-six.vercel.app`) — `403`, bitta ham so'rov ketmaydi.
- Jurnal fayli nomi `.test.json` bilan tugashi shart.
- Yozuv o'chirilmaydi: `isActive=false` va `groupIds=[]`.
- Parol va token chatga, logga va git'ga chiqmaydi.

## 4. Hujjat va konfiguratsiya

- `docs/yb-3110/5-hr-offboarding.md` — to'liq hisobot: API cheklovlari, chek-list, stdio natijasi, WC izoh nusxasi.
- `agents/c-level/07-hr/agents.md` — Offboarding bo'limi va tool jadvali.
- `skills/mars-hr-operations/SKILL.md` — offboarding zanjiri va TEST qoidasi.
- `agents/c-level/registry.json` — mars-hr uchun 16 tool.
- `profiles/mars-hr/config.yaml` — 3 yangi tool ro'yxatga qo'shildi (`install.py all --sync` bilan).

## 5. Tekshiruv natijalari

| Tekshiruv | Natija |
|---|---|
| Unit testlar | `Ran 77 tests ... OK` (10 tasi yangi offboarding testi) |
| stdio `tools/list` | 51 tool, 3 tasi offboarding |
| Prod himoyasi | `403`, 0 so'rov |
| TEST backend yurishi | Test akkaunt yopildi, guruh uzildi, jurnal yozildi |
| Test ma'lumotni qaytarish | Bajarildi (foydalanuvchi) |

## 6. Git

- Tarmoq: `hr-b5-offboarding`, `mars-hr-yb3110` ustidan qurilgan.
- Commitlar: `058ebfc` (tool va chek-list), `3bce2c5` (hisobot yangilandi).
- PR #4: https://github.com/nF-2781/Rustam-hermesi/pull/4 (base `mars-hr-yb3110`).
- Farq: 14 fayl, +702 / -14 qator.

## 7. Chetlanish (halol yozuv)

MARS LMS backendida bo'shagan (`resigned`) status maydoni va DELETE endpointi yo'q.
Shuning uchun yozuv bazada qoladi, lekin `isActive=false` bo'ladi va guruhlari uziladi.
Sabab TEST jurnalga yoziladi. Bu vazifa bandiga to'liq mos kelmaydi — WC izohida shu yozildi.

## 8. Ochiq qismlar

| # | Nima | Sabab | Kim qiladi |
|---|---|---|---|
| 1 | Suhbat skrini | Root `.env` da `OPENROUTER_API_KEY` bo'sh | Kalit qo'yilgach men ishga tushiraman |
| 2 | WC holatini REVIEW ga o'tkazish | WC ga ulanish yo'q | Foydalanuvchi |
| 3 | `bo'shagan` status maydoni | Backend'da maydon yo'q | Backend jamoasi |

## 9. Keyingi qadam

1. Root `.env` ga `OPENROUTER_API_KEY=sk-...` qo'yish.
2. `hermes -p mars-hr -z "<ariza bilan bo'shatish so'rovi>"` bilan suhbatni olish.
3. Ekranni WC vazifasiga qo'shish va holatni REVIEW ga o'tkazish.
