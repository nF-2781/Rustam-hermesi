# PENDING_INFORMATION — HR agent

Bu fayl **tasdiqlanmagan** ma'lumotlarni saqlaydi. Bu yerdagi band yopilmaguncha
agent o'sha mavzuda yakuniy xulosa chiqarmaydi va raqamni o'zi to'qimaydi.

Holat: 2026-12-12. Egasi: Muhammadali (Chihuahua).

## 1. 5371-guruh xabari

| Savol | Holat |
|---|---|
| Xabar matni repo'da bormi? | **Qisman.** Egasi bergan mazmun `docs/yb-3110/6-hr-topshiriq.md` da yozilgan (lavozimlar 16 ta, 13 maydon, 11 bandli tuzilma). Asl xabar nusxasi va uning screenshoti repo'da yo'q. |
| Nima kerak | 5371 xabarining asl nusxasi yoki screenshoti — so'zma-so'z mosligini tekshirish uchun. |

## 2. Filiallar

| Savol | Holat |
|---|---|
| Production filiallar ro'yxati (nom, ID, manzil, menejer) | **Yo'q.** Faqat `B-TEST` / `Test Branch` tasdiqlangan. |
| Kim beradi | Egasi yoki COO. |

## 3. Lavozimlar va maosh

| Savol | Holat |
|---|---|
| Har lavozim uchun tasdiqlangan maosh oralig'i | **Yo'q.** |
| Har lavozim uchun shtat soni | **Yo'q.** |
| Lavozim talab profili (tajriba, til, jadval) | **Yo'q.** |
| Filtr mezonlari va 70/40 chegarasi tasdiqlanganmi? | **Yo'q** — `6-hr-topshiriq.md` taklif qiladi, egasi tasdiqlamagan. |
| Kim beradi | Egasi + CFO (maosh). |

## 4. Hisobot zanjiri (filial ichida)

| Savol | Holat |
|---|---|
| `reporting-structure.md` §3 dagi zanjir tasdiqlanganmi? | **Yo'q** — 5371 ro'yxatidan chiqarilgan taklif. |
| `branch_manager` va `rop_callcenter` dan boshqa lavozimlar uchun son chegarasi | **Yo'q.** |
| Kim beradi | Egasi / CEO. |

## 5. Tuzilma farqi: 11 band va 7 sub-agent

5371 xabari **11 bandli** HR tuzilmani so'raydi:

1. HR manager
2. HR specialist — hujjatlar
3. HR specialist — onboarding
4. L&D specialist
5. HR administrator
6. Employee Relations specialist
7. Compensation & Benefits specialist
8. AI-recruiter
9. Recruiting coordinator
10. Screening analyst
11. Documents intake specialist

Bu vazifa esa **7 ta sub-agent** talab qiladi. Hozirgi qamrov:

| 5371 bandi | Qaysi agent qamraydi |
|---|---|
| 1 HR manager | `mars-hr` |
| 2 HR specialist — hujjatlar | `05 hr-administrator` |
| 3 HR specialist — onboarding | `02 hr-specialist-employee-management` |
| 4 L&D specialist | `04 learning-development` |
| 5 HR administrator | `05 hr-administrator` |
| 6 Employee Relations | `06 employee-relations` |
| 7 Compensation & Benefits | `07 compensation-benefits` |
| 8 AI-recruiter | `01 ai-recruiter` |
| 9 Recruiting coordinator | `01 ai-recruiter` (qism) |
| 10 Screening analyst | `01 ai-recruiter` (qism) |
| 11 Documents intake specialist | `05 hr-administrator` (qism) |

**Yechilmagan:** 9, 10, 11 — alohida agent bo'ladimi yoki AI-recruiter/HR
Administrator ichidagi vazifami? Egasi tasdig'i kerak. Tasdiqlanmaguncha ular
7 sub-agent ichida vazifa sifatida yuritiladi va `registry.json` ga yangi agent
qo'shilmaydi.

## 6. Test muhiti

| Savol | Holat |
|---|---|
| Test backend manzili (API base URL) | **Tasdiqlanmagan.** Yozma tasdiq bo'lmay, agent backendga so'rov yubormaydi. |
| Test filial ID | `B-TEST` — shartli belgi, backendda mavjudligi tekshirilmagan. |
| Test Telegram bot tokeni va guruhi | **Yo'q.** Tokenni faqat egasi beradi; chatga yozilmaydi. |
| Xodim yozuvini yaratishga ruxsat (`staff-accounts` test endpoint) | **Yo'q** — yozuv tool'i hali ulanmagan. |

## 7. Repo bo'yicha eslatma

Eski sub-agent papkalari `sub-agents/_legacy/` ga ko'chirildi:

- `_legacy/01-workforce-capacity-analyst/` — mentor yuklamasi; vazifasi hozir
  `03-hr-specialist-performance-management` ichida.
- Eski `02-employee-onboarding-assistant` va `03-mentor-quality-analyst` papkalari
  bo'sh edi (faqat katalog), shuning uchun o'chirildi. Mazmun yo'qolmagan.

Eski yo'llar `docs/yb-3110/6-hr-topshiriq.md` §10 da hali eski nom bilan turadi.
