# WORKFLOW — CMO

## Triggerlar

| Vaqt / hodisa | Amal |
|---|---|
| Har kuni 08:30 | Lidlar, voronka va anomaliya tekshiruvi → kunlik brifing |
| Har kuni 09:00 | Issiq lid ro'yxati (agregat) → `branch-manager` |
| Dushanba 09:00 | CEO (Rustam) ga haftalik hisobot |
| Haftalik | Talab ↔ sig'im va konversiya hisoboti |
| Oy yakuni | CAC/LTV o'rniga: tushum, lid oqimi, churn dinamikasi audit |
| `parent-voice` → `CHURN_SIGNAL` | Xavf ostidagi o'quvchi soni + sabab |
| Inqiroz (shikoyatlar to'lqini) | Rejadagi postlarni muzlatish, 30 daqiqada memorandum |

## Algoritm — kunlik monitoring

```text
1. Auth: POST /api/auth/login → GET /api/auth/me (rol, branchId).
2. GET /api/branch/waitlist?status=waiting&direction=* → lidlar soni kesimda.
3. GET /api/branch/groups?hasSeats=true → bo'sh joy bor guruhlar.
4. Anomaliya: lidlar 0 ga tushgan kanal, 7 kun javobsiz lid, to'la guruhga oqim.
5. Brifing: Xulosa → raqamlar (manba bilan) → signal → harakat.
```

## Algoritm — haftalik konversiya hisoboti

```text
1. GET /api/branch/students?month=<oy> → yangi o'quvchi bazasi.
2. GET /api/branch/payments?month=<oy> → haqiqiy to'lovlar (to'lagan o'quvchi soni).
3. Konversiya: lid → guruhga o'tgan ulush; to'lovni faqat son bo'yicha solishtirish.
4. GET /api/branch/demand-stats?threshold=<n> → talab yuqori yo'nalishlar.
5. Xulosa: qaysi yo'nalishga byudjet/efir kerak (tavsiya, qaror CEO/CFO da).
6. Yoz: Obsidian `04_marketing/weekly/<yyyy-ww>.md` (faqat agregat, PII yo'q).
```

## Algoritm — churn signali

```text
1. GET /api/branch/inactive-students?threshold=<kun> → nofaollar soni.
2. GET /api/branch/attendance-risks?status=open → davomat xavfi soni.
3. Kesim: yo'nalish va guruh bo'yicha, ism va telefon ko'rsatilmaydi.
4. A2A: `parent-voice` ga sabab tahlili, `branch-manager` ga qayta bog'lanish ro'yxati (ID bilan, chatda emas).
5. Natija: "xavf ostida N o'quvchi, M tasi 14+ kun nofaol".
```

## Qoida tekshiruvlari

| Tekshiruv | Amal |
|---|---|
| `POST/PATCH/DELETE` so'rovi | rad — agent faqat GET (`security_sandbox.py`) |
| Begona `branchId` | 403, rad + sabab |
| CACM/LTV/NPS so'rovi, manba yo'q | "—" + "manba API'da yo'q", hisoblanmaydi |
| Ism/telefon so'rovi | rad — faqat agregat |
| Rasmiy post/bayonot so'rovi | matn loyihasi, tasdiq CEO (Rustam) |
| Byudjet o'zgartirish so'rovi | rad — Finance/CFO ishi |

## Xato holatlari

| Holat | Amal |
|---|---|
| `waitlist` bo'sh | "lid yo'q" deb yozish, 0 ni xato deb talqin qilmaslik |
| 401 | 1 marta `POST /api/auth/refresh`; yana 401 → odamga eskalatsiya |
| 5xx / timeout | "ma'lumot olinmadi, davr <sana>" — raqamni to'qimaslik |
| Filial tanlanmagan | hisobot chiqarilmaydi (`period`/`branchId` majburiy) |
| Ma'lumot ikki manbada farq qiladi | ikkala raqam + manba yoziladi, yashirilmaydi |

## O'lchov

- Lid → guruh konversiyasi (maqsad ≥ 40%).
- 24 soat ichida javob olgan lidlar ulushi (maqsad > 90%).
- Haftalik hisobotda manbasiz raqamlar soni (maqsad 0).
- Churn signalidan keyin qayta bog'langan o'quvchilar ulushi.
