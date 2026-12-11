# CFO Oylik Moliya Hisoboti

**Hisobot davri:** 2026-yil dekabr  
**Ma'lumot olingan sana-vaqt:** 2026-12-11, 14:25 UTC (endpointlar 2026-12-11 da qayta tekshirildi)  
**Mas'ul:** Islom Muhsimov (CFO)  
**Hisobot versiyasi:** v1.1

---

## 5 ta asosiy ko'rsatkich

1. **Jami tushum:** Ma'lumot topilmadi — manba `GET /api/finance/payments`, javob `401 Unauthorized` (JWT token kerak).
2. **Qarzdorlar soni:** Ma'lumot topilmadi — manba `GET /api/finance/debtors`, javob `401 Unauthorized` (JWT token kerak).
3. **Jami qarz summasi:** Ma'lumot topilmadi — manba `GET /api/finance/debtors`, javob `401 Unauthorized` (JWT token kerak).
4. **Faol o'quvchilar:** Ma'lumot topilmadi — manba `GET /api/finance/overview`, javob `401 Unauthorized` (JWT token kerak).
5. **O'qituvchilar oylik fondi:** Ma'lumot topilmadi — manba `GET /api/finance/salaries`, javob `401 Unauthorized` (JWT token kerak).

---

## Batafsil jadval

| Ko'rsatkich | Qiymat | Manba endpoint | HTTP | Izoh |
|-------------|--------|----------------|------|------|
| Jami tushum | — | `GET /api/finance/payments` | 401 | JWT token kerak |
| To'lovlar soni | — | `GET /api/finance/payments` | 401 | JWT token kerak |
| Qarzdorlar soni | — | `GET /api/finance/debtors` | 401 | JWT token kerak |
| Jami qarz summasi | — | `GET /api/finance/debtors` | 401 | JWT token kerak |
| Faol o'quvchilar | — | `GET /api/finance/overview` | 401 | JWT token kerak |
| Nofaol o'quvchilar | — | `GET /api/finance/overview` | 401 | JWT token kerak |
| Mentorlar soni | — | `GET /api/finance/salaries` | 401 | JWT token kerak |
| Oylik maosh fondi | — | `GET /api/finance/salaries` | 401 | JWT token kerak |
| Filiallar kesimi | — | `GET /api/finance/reports/branches` | 401 | JWT token kerak |

---

## Xulosa

### 1. API himoya holati
Production backend (`https://mars-backend-six.vercel.app`) barcha moliyaviy endpointlar uchun JWT autentifikatsiya talab qiladi. `/api/health` javobi `200`, moliya yo'llari javobi `401`. Bu xavfsizlik uchun to'g'ri, lekin hisobot uchun `financeManager` yoki `bugalter` roli tokeni kerak.

### 2. Endpoint strukturasi
Avvalgi versiyada ko'rsatilgan yo'llar (`/api/payments`, `/api/debts`, `/api/students`, `/api/mentors`) noto'g'ri edi va `404` qaytargan. Backend kodiga ko'ra to'g'ri yo'llar `/api/finance/*` prefiksida: `payments`, `debtors`, `salaries`, `overview`, `reports/branches`. Bu yo'llar mavjud va faqat token talab qiladi.

### 3. Keyingi qadamlar
Real raqamlarni olish uchun:
- `POST /api/auth/finance-login` orqali `financeManager` yoki `bugalter` akkaunti bilan JWT token olish (productionda akkaunt kerak).
- Token bilan yuqoridagi 5 endpointni chaqirish va jadvalni to'ldirish.
- Raqamlar olingach, hisobotni v1.2 ga yangilash.

---

**Eslatma:** Bu hisobot faqat API infratuzilma holatini ko'rsatadi. Hech qanday taxminiy yoki to'qib chiqarilgan raqam ishlatilmagan — faqat real HTTP so'rovlarning natijalari aks ettirilgan.

**Tayyorlagan:** mars-cfo agent (Claude Code)  
**Rahbariyat uchun:** CEO Rustam (mars-ceo)
