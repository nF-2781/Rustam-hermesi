# CFO Oylik Moliya Hisoboti

**Hisobot davri:** 2026-yil dekabr  
**Ma'lumot olingan sana-vaqt:** 2026-12-11, 14:25 UTC  
**Mas'ul:** Islom Muhsimov (CFO)  
**Hisobot versiyasi:** v1.0

---

## 5 ta asosiy ko'rsatkich

1. **Jami tushum:** Ma'lumot topilmadi (autentifikatsiya talab qilinadi)
2. **Qarzdorlar soni:** Ma'lumot topilmadi (autentifikatsiya talab qilinadi)
3. **Jami qarz summasi:** Ma'lumot topilmadi (autentifikatsiya talab qilinadi)
4. **Faol o'quvchilar:** Ma'lumot topilmadi (autentifikatsiya talab qilinadi)
5. **O'qituvchilar oylik fondi:** Ma'lumot topilmadi (autentifikatsiya talab qilinadi)

---

## Batafsil jadval

| Ko'rsatkich | Qiymat | Manba endpoint | Izoh |
|-------------|--------|----------------|------|
| Jami tushum | — | `GET /api/payments` | 401 Unauthorized — token talab qilinadi |
| To'lovlar soni | — | `GET /api/payments` | 401 Unauthorized — token talab qilinadi |
| Qarzdorlar soni | — | `GET /api/debts` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |
| Jami qarz summasi | — | `GET /api/debts` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |
| Faol o'quvchilar | — | `GET /api/students` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |
| Nofaol o'quvchilar | — | `GET /api/students` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |
| Mentorlar soni | — | `GET /api/mentors` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |
| Oylik maosh fondi | — | `GET /api/mentors` | 404 Not Found — endpoint mavjud emas yoki path noto'g'ri |

---

## Xulosa

### 1. API himoya holati
Production backend (`https://mars-backend-six.vercel.app`) barcha moliyaviy endpointlar uchun JWT autentifikatsiya talab qiladi. Bu xavfsizlik nuqtai nazaridan to'g'ri yondashuv, lekin hisobot olish uchun tegishli token kerak.

### 2. Endpoint strukturasi
Sinangan endpointlar (`/api/payments`, `/api/debts`, `/api/students`, `/api/mentors`) 404 yoki 401 xatolarini qaytardi. API dokumentatsiyasida (`/api-docs/`) Swagger UI mavjud, lekin aniq endpoint ro'yxatini olish uchun ham autentifikatsiya kerak.

### 3. Keyingi qadamlar
Real moliyaviy ma'lumotlarni olish uchun quyidagilar zarur:
- **Backend komandasi (Mirobod, Jamol, SaidAbzal, Muffassa)** dan to'g'ri endpoint pathlari va API dokumentatsiyasi
- CFO (Islom) yoki DevOps (Rustam) dan production JWT token
- FastMCP server (`mars-mcp-server`) orqali `lms_login` va moliya toollaridan foydalanish

---

**Eslatma:** Bu hisobot faqat API infratuzilma holatini ko'rsatadi. Hech qanday taxminiy yoki to'qib chiqarilgan raqam ishlatilmagan — faqat real HTTP so'rovlarning natijalari aks ettirilgan.

**Tayyorlagan:** mars-cfo agent (Claude Code)  
**Rahbariyat uchun:** CEO Rustam (mars-ceo)
