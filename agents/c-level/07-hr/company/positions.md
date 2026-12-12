# MARS — Positions

Manba: 5371-guruh xabari (egasi bergan ro'yxat), `docs/yb-3110/6-hr-topshiriq.md` §2.
Bu ro'yxat **statik**: o'chirilmaydi va o'zgartirilmaydi, faqat to'ldiriladi.
Yangi lavozim faqat §3 tartibida qo'shiladi.

## 1. Statik lavozimlar (16)

| Kod | Lavozim | Bo'lim | Soni | Daraja |
|---|---|---|---|---|
| `branch_admin` | Filial administratori | Filial | bir nechta | filial |
| `branch_manager` | Filial manager | Filial | **bitta** | filial |
| `curator` | Curator | O'quv | bir nechta | filial |
| `mentor` | Mentor | O'quv | bir nechta | filial |
| `cleaner` | Farrosh | Xo'jalik | bir nechta | filial |
| `tutor` | Tutor | O'quv | bir nechta | filial |
| `academy_manager` | Academy manager | Akademiya | **bitta** | academy |
| `academy_methodist` | Academy methodist | Akademiya | **bitta** | academy |
| `sales_callcenter` | Sotuv manager (call-centre) | Sotuv | bir nechta | filial |
| `rop_callcenter` | ROP — sotuv managerlar rahbari | Sotuv | **bitta** | filial |
| `auditor` | Auditor | Audit | bir nechta | kompaniya |
| `cfo` | CFO | C-level | bitta | c-level |
| `coo` | COO | C-level | bitta | c-level |
| `cpo` | CPO | C-level | bitta | c-level |
| `cto` | CTO | C-level | bitta | c-level |
| `axo` | AXO | Xo'jalik | bitta | kompaniya |

Qoida: `branch_manager` va `rop_callcenter` — filialga **bitta**. Band bo'lsa
agent ogohlantiradi va qoralamani "ziddiyat" deb belgilaydi.

## 2. Lavozim sxemasi

| Maydon | Tur | Majburiy | Izoh |
|---|---|---|---|
| `role_id` | string | ✅ | slug, lotin: `sales_callcenter` |
| `title` | string | ✅ | Ko'rsatiladigan nom |
| `department` | enum | ✅ | `filial` / `oquv` / `xojalik` / `akademiya` / `sotuv` / `audit` / `c-level` |
| `level` | enum | ✅ | `filial` / `academy` / `company` / `c-level` |
| `headcount_limit` | int \| null | ⬜ | `1` — bitta; `null` — bir nechta |
| `source` | enum | ✅ | `static` / `dynamic` |
| `status` | enum | ✅ | `draft` / `approved` |

## 3. Dinamik lavozim (AI orqali)

Egasi "yangi lavozim qo'sh" desa:

1. So'ra: nomi, bo'limi, vazifalari (1–3 qator), darajasi, soni.
2. `role_id` yasa: kichik harf, `_` bilan ajratilgan, lotin.
3. Takrorlanishni tekshir: bir xil nom yoki slug bo'lsa — mavjudini ko'rsat,
   yangisini yaratma.
4. Qoralama tayyorla (`status: draft`, `source: dynamic`).
5. HR Manager tasdig'ini so'ra. Tasdiqsiz ro'yxatga qo'shilmaydi.
6. Tasdiqdan keyin lavozim hodim qo'shish ro'yxatida ko'rinadi.

Dinamik lavozim statik lavozimni o'chira olmaydi, nomini o'zgartira olmaydi.
Maosh oralig'i lavozim bilan birga belgilanmaydi — u Compensation & Benefits ishi.

## 4. Noma'lum

Har lavozim uchun tasdiqlangan maosh oralig'i, shtat soni va talab profili repo'da
yo'q. Ular `PENDING_INFORMATION.md` §3 da so'ralgan.
