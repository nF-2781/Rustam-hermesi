# CFO Oylik Moliya Hisoboti

**Hisobot davri:** 2026-12 (API so'rovida shu davr ko'rsatilgan)  
**Ma'lumot olingan sana:** 2026-12-12  
**Mas'ul:** Islom Muhsimov (CFO)  
**Hisobot versiyasi:** v1.2  
**Ma'lumot manbai:** `https://mars-backend-six.vercel.app` (mars-backend-six), login roli: `admin`

---

## 5 ta asosiy ko'rsatkich

1. **Jami tushum:** 5 753 106 UZS (to'lovlar: 6) — manba `GET /api/finance/overview?period=2026-12` → `overview.totalIncome`.
2. **Jami xarajat:** 49 101 150 UZS — manba `GET /api/finance/overview?period=2026-12` → `overview.totalExpense`.
3. **Sof natija:** -43 348 044 UZS — manba `GET /api/finance/overview?period=2026-12` → `overview.netProfit`.
4. **Qarzdorlar:** 9 ta, jami 9 000 000 UZS — manba `GET /api/finance/debtors?limit=1` → `totalDebtors, totalDebtSum`.
5. **O'qituvchilar oylik fondi (to'langan):** 44 001 250 UZS, 14 yozuv — manba `GET /api/finance/salaries?limit=1&status=paid` → `totalAmount, total`.

---

## Jadval: filial kesimi

| Filial | Tushum | Xarajat | Foyda |
|---|---|---|---|
| Test Branch | 5 753 106 UZS | 5 100 000 UZS | 653 106 UZS |
| Yunusobod | 0 UZS | 0 UZS | 0 UZS |
| Chilonzor | 0 UZS | 0 UZS | 0 UZS |
| yunisobod | 0 UZS | 0 UZS | 0 UZS |

Manba: `GET /api/finance/reports/branches?period=2026-12` → `branches[].income, expense, profit`.

---

## Xulosa

### 1. Tushum va xarajat
Tushum 5 753 106 UZS (6 to'lov), xarajat 49 101 150 UZS. Sof natija -43 348 044 UZS. Xarajat tushumdan katta.
Manba trendi: 2026-10: tushum 3 550 000 UZS, xarajat 49 101 150 UZS; 2026-11: tushum 2 203 106 UZS, xarajat 0 UZS.
Manba: `GET /api/finance/overview?period=2026-12`.

### 2. Qarzdorlik
Qarzdorlar soni 9, jami qarz 9 000 000 UZS. Manba: `GET /api/finance/debtors?limit=1`.

### 3. Oylik fond
O'qituvchilar oylik fondi (to'langan) 44 001 250 UZS, 14 yozuv. Manba: `GET /api/finance/salaries?limit=1&status=paid`.
Eng katta tushum: Test Branch — 5 753 106 UZS, foyda 653 106 UZS.

---

## Diqqat (ochiq eslatmalar)

- Raqamlar `Test Branch` va sinov yozuvlarini o'z ichiga oladi. Bu real o'quvchi/o'qituvchi ma'lumoti emas.
- `period=2026-12` so'rovi yuborildi. Lekin javobdagi `monthlyTrend` da 2026-12 nol, summalar oldingi oylarga to'g'ri keladi. Demak davr filtri javobga ta'sir qilmagan bo'lishi mumkin. Summalar API qaytargan umumiy qiymat sifatida yozildi.
- Raqam faqat API javobidan olinadi. Javob 200 bo'lmasa yoki maydon yo'q bo'lsa, shu yerda "Ma'lumot topilmadi" deb yoziladi. Taxminiy raqam ishlatilmaydi.

**Tayyorlagan:** mars-cfo agent  
**Rahbariyat uchun:** CEO Rustam (mars-ceo)
