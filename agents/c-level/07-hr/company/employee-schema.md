# MARS — Employee Schema

Xodim qo'shish maydonlari. Manba: 5371-guruh xabari,
`docs/yb-3110/6-hr-topshiriq.md` §3.2, §6, §7.

## 1. Maydonlar

| # | Field name | Display name | Data type | Required | Validation | Example | Access |
|---|---|---|---|---|---|---|---|
| 1 | `first_name` | Ismi | string | ✅ | 2–40 harf, bo'sh joy bilan | `Test` | internal |
| 2 | `last_name` | Familiyasi | string | ✅ | 2–40 harf | `Testov` | internal |
| 3 | `age` | Yoshi | int | ✅ | 16–70, butun son | `25` | internal |
| 4 | `phone` | Telefon | string | ✅ | `+9989000000XX` — **faqat test** | `+998900000007` | restricted |
| 5 | `email` | Gmail | string | ✅ | `*@example.com` yoki `test.*@gmail.com` | `test.mentor@example.com` | internal |
| 6 | `gender` | Jinsi | enum | ✅ | `erkak` / `ayol` | `erkak` | confidential |
| 7 | `experience` | Ish tajribasi | string | ✅ | yil + qisqa izoh; `0 yil` ruxsat | `3 yil, matematika` | internal |
| 8 | `address` | Address | string | ✅ | 5–120 belgi; test: `Test shahar, Test ko'chasi N` | `Test shahar, Test ko'chasi 1` | restricted |
| 9 | `passport` | Passport | string | ✅ | `AA000000X` — **faqat test** | `AA0000001` | restricted |
| 10 | `role_id` | Lavozim | enum | ✅ | `positions.md` ro'yxatidan | `mentor` | internal |
| 11 | `branch_id` | Filial | enum | ✅ | `branches.md` ro'yxatidan | `B-TEST` | internal |
| 12 | `start_date` | Boshlash sanasi | date | ⬜ | `YYYY-MM-DD`; bo'sh bo'lsa "kelishiladi" | `2026-12-15` | internal |
| 13 | `password` | Parol | string | — | Agent yaratadi; 12 belgi, 4 toifa | `***` | restricted |

Qo'shimcha tizim maydonlari: `employee_id` (`EMP-TEST-0001`), `status`
(`draft`/`approved`/`active`/`archived`), `source` (maydon manbasi),
`password_hash`, `created_by`, `created_at`, `test_mode` (`true`).

## 2. Access darajalari

| Daraja | Kim ko'radi |
|---|---|
| `internal` | HR Manager, HR Administrator, tegishli sub-agent |
| `confidential` | HR Manager, Compensation & Benefits, bevosita rahbar (ruxsat bilan) |
| `restricted` | HR Manager va HR Administrator; hisobotda maskalanadi |

Guruh va hisobotda: `+998 90 *** ** 07`, `AA******1`.

## 3. Majburiy savol tartibi

1. Ismi, familiyasi, yoshi.
2. Telefon, Gmail, jinsi.
3. Ish tajribasi, address, passport.
4. Lavozim, filial, boshlash sanasi.

Bir xabar ichida **ko'pi bilan 3 savol**, raqamlangan, har birida format namunasi.
Faol maydon qayta so'ralmaydi. "Bilmadim" → `unknown` va qoralamada ko'rinadi.

## 4. Qoralama sxemasi (test)

```json
{
  "employee_id": "EMP-TEST-0001",
  "branch_id": "B-TEST",
  "role_id": "mentor",
  "first_name": "Test",
  "last_name": "Testov",
  "age": 25,
  "phone": "+998900000007",
  "email": "test.mentor@example.com",
  "gender": "erkak",
  "experience": "3 yil, matematika",
  "address": "Test shahar, Test ko'chasi 1",
  "passport": "AA0000001",
  "start_date": "2026-12-15",
  "status": "draft",
  "test_mode": true,
  "source": {"first_name": "cv", "phone": "owner", "role_id": "owner"},
  "created_by": "mars-hr"
}
```

`password_hash` qoralamada ko'rinmaydi; faqat yozuv yaratilganda hisoblanadi.
`source` qiymatlari: `cv`, `owner`, `agent`, `unknown`.

## 5. Tekshiruv qoidalari

1. Telefon test shabloniga tushmasa — rad: "Iltimos, test raqam kiriting: +9989000000XX.
   Haqiqiy raqam kiritilmaydi."
2. Passport test shabloniga tushmasa — xuddi shunday rad, `AA000000X` namunasi bilan.
3. Email real domenda bo'lsa — ogohlantir va `@example.com` taklif qil.
4. Rad etilgan qiymat log, xotira va qoralamaga yozilmaydi.
5. Telefon yoki passport bo'yicha dublikat: "Bu raqam bazada bor: <ism>, <lavozim>.
   Yangilash yoki yangi yozuv?" — tanlovsiz yozuv yaratilmaydi.
6. Parol: 12 belgi, katta/kichik harf, raqam, belgi; `0/O`, `1/l/I` yo'q; bir marta
   ko'rsatiladi; logga va qoralamaga yozilmaydi.
7. Tasdiq (`Ha`) bo'lmaguncha `status` `draft` bo'lib qoladi va yozuv yaratilmaydi.

## 6. Chegara

Haqiqiy shaxsning passporti, telefoni va manzili bu sxema bo'yicha **qabul
qilinmaydi**. Test maydonlari production yozuviga o'tkazilmaydi.
