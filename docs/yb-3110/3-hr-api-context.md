# MARS LMS API — HR bo'limi uchun kerakli qism

Manba: `https://mars-backend-six.vercel.app/api-docs.json`
(OpenAPI 3.0.3, `title: MARS LMS — Complete Backend, Finance & AI API`, versiya 2.0.0, 218 ta yo'l)
Olingan sana: 2026-12-10. Swagger sahifasi (`/api-docs/`) — Swagger UI, uning ma'lumot fayli `/api-docs.json`.

Barcha yo'llar `bearerAuth` (JWT) talab qiladi, agar pastda boshqasi yozilmagan bo'lsa.

## 1. Kirish (token olish)

| Metod | Yo'l | Izoh |
|---|---|---|
| POST | `/api/auth/login` | Auth kerak emas |
| POST | `/api/auth/refresh` | Tokenni yangilash |
| POST | `/api/auth/logout` | Chiqish |
| GET | `/api/auth/me` | Joriy foydalanuvchi |

`POST /api/auth/login` body:

```
identifier   string   — telefon yoki email
role         enum     — owner|admin|mentor|student|parent|intern|financeManager|bugalter|auditor|bm|tutor
phone        string
email        string
password*    string   (majburiy)
```

## 2. Hodim qo'shish — asosiy yo'l

### POST `/api/branch/staff-accounts`
"Auditor, boshqaruvchi, tutor, intern yoki mentor akkaunti yaratish"

```
role*        enum(auditor|bm|tutor|intern|mentor)
firstname*   string
lastname*    string
phone*       string
password*    string
email        string   — "Mentor uchun majburiy"
groupIds     string[] — ixtiyoriy, guruhga biriktirish
```

### GET `/api/branch/staff-accounts`
Filialga biriktirilgan xodimlar. Javob "parolsiz staff ro'yxati".

### PATCH `/api/branch/staff-accounts/{role}/{id}`
"Xodim paroli, faolligi yoki guruhlarini yangilash". Path `role` — `auditor|bm|tutor|intern|mentor`.

```
password              string
isActive              boolean
groupIds              string[]
assignToCurrentBranch boolean  — eski mentor akkauntini shu filialga biriktirish
```

O'chirish (DELETE) yo'li **yo'q**. Xodim faqat `isActive: false` bilan o'chiriladi.

### Moliya xodimlari — alohida yo'l

`POST /api/finance/staff` — "Yangi moliya xodimi yoki buxgalter yaratish (parol xeshlanadi)"

```
role*        enum(financeManager|bugalter)
firstname*   string
lastname*    string
phone*       string
password*    string
email        string
branch       string
salary       number
```

`GET /api/finance/staff` — ro'yxat.

### Filial admini

| Metod | Yo'l | Izoh |
|---|---|---|
| GET | `/api/branch/admins` | BM va Admin uchun |
| POST | `/api/branch/admins` | Body sxemasi hujjatda ko'rsatilmagan (bo'sh `object`) |
| PATCH / DELETE | `/api/branch/admins/{id}` | |

### Eski mentor yo'llari

| Metod | Yo'l |
|---|---|
| GET | `/mentors` |
| POST | `/mentors/create` (body sxemasi hujjatda yo'q) |
| GET | `/api/branch/mentors` — guruhga biriktirish uchun faol mentorlar |

Yangi kod uchun `/api/branch/staff-accounts` ishlatiladi; `/mentors/create` — eski yo'l.

## 3. Guruh (xodimni biriktirish uchun)

| Metod | Yo'l | Izoh |
|---|---|---|
| GET | `/api/branch/groups` | Query: `search`, `hasSeats`, `schedule` |
| POST | `/api/branch/groups` | `name*`, `mentorId*`, `courseId`, `direction`, `schedule`, `capacity`, `studentIds[]` |
| GET | `/api/branch/mentors` | Faol mentorlar |

`groupIds` noto'g'ri bo'lsa akkaunt yaratilmaydi. Shuning uchun guruh ID'sini akkaunt yaratishdan oldin tekshirish kerak.

## 4. To'liq bo'lmagan ma'lumot → savol berish qoidasi

Hodim qo'shish tool'i shu tartibda ishlaydi:

1. Foydalanuvchi matnidan maydonlarni yig'ish.
2. `role` bo'yicha shartli maydonlarni qo'shish:
   - `mentor` → `email` majburiy;
   - `financeManager` / `bugalter` → `/api/finance/staff`, `salary` ixtiyoriy;
   - `bm` / `auditor` / `tutor` / `intern` → `email` ixtiyoriy.
3. `missing_fields[]` bo'sh bo'lmasa — yozmasdan savol qaytarish (bir marta, hamma maydonni birga so'rash).
4. `missing_fields[]` bo'sh bo'lsa — qoralama (draft) ko'rsatish: metod, yo'l, body, qaysi filial.
5. Faqat foydalanuvchi tasdiqlagach `POST` yuborish. Parol javobda qaytmaydi, faqat bir marta ko'rsatiladi.

## 5. Nima qurildi (2026-12-10)

| Qism | Fayl | Holat |
|---|---|---|
| HR MCP tool'lari (4 ta) | `mcp-servers/mars_lms/hr_tools.py` | Yozildi, 67 ta test o'tdi, jonli o'qish tekshirildi |
| HTTP klient: `post`, `patch` | `mcp-servers/mars_lms/scoped_client.py` | Qo'shildi |
| Ro'yxatga olish | `mcp-servers/mars_lms/profile_tools.py` | `register_hr_tools` ulandi |
| Sub-agent 1 | `agents/c-level/07-hr/sub-agents/02-staff-onboarding-officer/` | `soul.md` + `agents.md` |
| Sub-agent 2 | `agents/c-level/07-hr/sub-agents/03-staff-record-auditor/` | `soul.md` + `agents.md` |
| Registry | `agents/c-level/registry.json` | HR: 13 tool, 3 child, 2 yangi specialist |
| Skill | `skills/mars-hr-operations/SKILL.md` | Yaratildi |
| Profillar | `profiles/mars-hr`, `profiles/mars-ceo` | `install.py --sync`, 14/14 `--check` OK |

Tool'lar:

| Tool | Turi | Izoh |
|---|---|---|
| `hr_staff_accounts` | o'qish | Ro'yxat + rol bo'yicha son, telefon/email maskalangan |
| `hr_staff_account_intake` | o'qish | `missing_fields` qaytaradi, hech narsa yozmaydi |
| `hr_staff_account_create` | yozish | `confirm=True` shart, parol serverda, bir marta |
| `hr_staff_account_set_active` | yozish | `confirm=True` shart, o'chirish o'rniga |

Jonli o'qish natijasi (test filiali): 16 xodim — 8 mentor, 4 tutor, 2 bm, 2 intern.
Yozish (hisob yaratish) **hali sinalmagan**: prod'ga yozish uchun ruxsat kerak.

## 6. Hujjatda yo'q narsalar

- Lavozim, shartnoma, hujjat, ish staji, tug'ilgan sana maydonlari — staff-accounts sxemasida yo'q.
- Xodimni o'chirish (DELETE) — yo'q.
- `bm`, `auditor`, `tutor`, `intern` uchun `salary` maydoni — yo'q (faqat moliya xodimlarida).
- `POST /api/branch/admins` va `POST /mentors/create` body sxemasi — hujjatda bo'sh.
