---
name: mars-hr-operations
description: "MARS LMS HR operatsiyalari: xodim akkaunti qo'shish, ishdan bo'shatish (offboarding) chek-listi va yuklama hisoboti — mars_lms MCP tool'lari orqali."
version: 1.0.0
author: Rustam
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [mars, hr, lms, mcp, staff, onboarding, offboarding, uzbekistan]
    related_skills: [mars-lms-operations]
---

# MARS HR — xodim akkaunti va yuklama

Bu skill `mars_lms` MCP serverining HR tool'lari bilan ishlaydi. Tool nomlari
Hermes ichida `mcp__mars_lms__<tool>` ko'rinishida chaqiriladi.

## Asosiy qoida

**Ma'lumot to'liq bo'lmasa — yozma.** Avval savol ber, keyin yoz.
`confirm=True` faqat foydalanuvchi aniq "ha" degandan keyin qo'yiladi.

## 1. Xodim qo'shish

```
login  →  branch_me  →  hr_staff_account_intake  →  [savol]  →  hr_staff_account_create(confirm=True)
```

| # | Tool | Nima uchun |
|---|---|---|
| 1 | `login` | Filial akkaunti bilan kirish (`.env`, parol chatga yozilmaydi) |
| 2 | `branch_me` | Qaysi filialga yozayotganini tasdiqlash |
| 3 | `hr_staff_account_intake` | Maydonlarni tekshirish; hech narsa yozmaydi |
| 4 | `hr_staff_account_create` | Yozish; `confirm=True` shart |

Majburiy maydonlar: `role` (`auditor|bm|tutor|intern|mentor`), `firstname`,
`lastname`, `phone`. `mentor` uchun `email` ham majburiy.

### Zanjir qadamlari

1. Foydalanuvchi matnidan maydonlarni ol va `hr_staff_account_intake` ni chaqir.
2. `missing_fields` bo'sh bo'lmasa: **hammasini bir marta, birgalikda so'ra**.
   Har bir maydon uchun qisqa sabab yoz (masalan "mentor uchun majburiy").
   Shu yerda to'xta — yozma.
3. `missing_fields` bo'sh bo'lsa: qoralamani ko'rsat (rol, ism, maskalangan
   telefon/email, guruh soni, filial) va bitta "ha/yo'q" savol ber.
4. "Ha" dan keyin `hr_staff_account_create(confirm=True)`.
   Parol serverda yaratiladi va **faqat bir marta** qaytadi.
5. Natijani yoz: staff ID, parol, topshirish tartibi, keyingi tekshiruv.

### Xato holatlari

| Kod | Ma'nosi | Nima qilish |
|---|---|---|
| `400` | Maydon yoki rol xato | `missing_fields` ni ko'rsat, savol ber |
| `409` | Tasdiq yo'q | Foydalanuvchidan "ha" ol |
| `422` | Guruh ID topilmadi | `hr_staff_accounts` yoki `list_groups` bilan ID tekshir |
| `401/403` | Login yoki rol yetarli emas | Blokerni ayt, rol almashtirma |
| `429` | Rate limit | Bir necha soniyadan keyin qayta urin |

## 2. Ishdan bo'shatish (offboarding)

Asos: **ariza** yoki **rahbar qarori**. Agent o'zi ishdan bo'shatishni boshlamaydi.

```
hr_offboard_plan  →  [savol]  →  hr_offboard_execute(apply=False)  →  [ha]  →  hr_offboard_execute(confirm=True, apply=True)
```

| # | Tool | Nima uchun |
|---|---|---|
| 1 | `hr_offboard_plan` | Chek-list tuzadi; hech narsa yozmaydi, API'ga bormaydi |
| 2 | `hr_offboard_execute` | `apply=False` — quruq yurish; `apply=True` + `confirm=True` — bajarish |
| 3 | `hr_offboard_log` | TEST jurnal: kim, qaysi sabab bilan bo'shagan |

Majburiy maydonlar: `role`, `staff_id`, `document` (`ariza` yoki
`rahbar_qarori`), `reason` (kamida 5 belgi), `handover_to` (ishni qabul qiluvchi).
`last_working_day` — ixtiyoriy, `YYYY-MM-DD`.

### Chek-list (6 qadam)

| # | Qadam | Kim bajaradi |
|---|---|---|
| 1 | Asos hujjati qabul qilindi | HR |
| 2 | Akkauntni yopish (`isActive=false`) | Tool |
| 3 | Guruhlardan chiqarish (`groupIds=[]`) | Tool |
| 4 | Topshirish-qabul | `handover_to` |
| 5 | Oxirgi hisob — C&B | Moliya (qo'lda) |
| 6 | Bazada `bo'shagan` belgisi + sabab | Tool |

Xodim **o'chirilmaydi**. Sabab TEST jurnaliga yoziladi.

### TEST qoidasi

Tool faqat TEST backendga yozadi. `MARS_API_URL` prod bo'lsa, `403` qaytadi va
hech narsa yozilmaydi. Jurnal fayli `.test.json` bilan tugashi shart.

## 3. Akkauntni o'chirish

API'da `DELETE` yo'q. Faqat `hr_staff_account_set_active(is_active=false,
confirm=True)`. Yozuv bazada qoladi — foydalanuvchiga buni ayt.

## 4. Akkaunt holati hisoboti

```
login  →  hr_staff_accounts  →  mentors  →  list_groups
```

Hisobotda ko'rsat:

- rol bo'yicha sonlar (`counts_by_role`);
- mentorda `email_hint` yo'q → yozuv to'liq emas;
- `is_active: false` → akkaunt o'chirilgan;
- mentorda guruh yo'q → `list_groups` bilan tekshir, keyin gap deb yoz.

Telefon va email faqat maskalangan holda chiqadi. O'quvchi ma'lumoti chiqmaydi.

## 5. Yuklama (mavjud zanjir)

`mentor_workload_analysis(max_groups_per_mentor)` + `list_groups` →
guruh soni bo'yicha yuklama. Bu soat yoki sifat bahosi emas.
Tasdiqlangan me'yor bo'lmasa, foizni hisobla va "me'yor tasdiqlanmagan" deb yoz.

## Chiqish shakli

```markdown
## Xodim qo'shish — <sana>
- Filial: <nom / ID> | Rol: <role>
- Holat: qoralama | yaratildi | bloklandi

### Yetishmayotgan ma'lumot
- <maydon> — <sabab>

### Natija
- Staff ID: <id>
- Parol: bir marta ko'rsatildi
- Keyingi qadam: <tekshiruv>
```

## Taqiqlar

- Parolni chatdan qabul qilma, saqlama, takroran ko'rsatma.
- Foydalanuvchi "ha" demasa yozma.
- Oylik, lavozim, shartnoma, jarima maydonlarini o'ylab topma — API'da yo'q.
- Ishdan bo'shatish faqat ariza yoki rahbar qarori bilan. Jarima yoki haqorat taklif qilma.
- Oxirgi hisobni (C&B) tool bajarmaydi — qo'lda bajarilishini ayt.
- Xodimning to'liq telefon/email'ini hisobotga yozma.

## Tekshirish

```bash
.\\hermes.bat mcp test mars_lms
```

Kutilgan: `✓ Connected`. HR tool'lari ro'yxatda: `hr_staff_accounts`,
`hr_staff_account_intake`, `hr_staff_account_create`,
`hr_staff_account_set_active`, `hr_offboard_plan`, `hr_offboard_execute`,
`hr_offboard_log`.
