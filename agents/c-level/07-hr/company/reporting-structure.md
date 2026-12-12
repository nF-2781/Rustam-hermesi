# MARS — Reporting Structure

## 1. Umumiy zanjir

```
CEO — mars-ceo (Rustam, @rustam106)
└── HR Manager — mars-hr (Muhammadali)
    ├── 01 ai-recruiter
    ├── 02 hr-specialist-employee-management
    ├── 03 hr-specialist-performance-management
    ├── 04 learning-development
    ├── 05 hr-administrator
    ├── 06 employee-relations
    └── 07 compensation-benefits
```

Barcha 7 sub-agent **bevosita** HR Manager ga hisobot beradi.
Sub-agent boshqa sub-agentga delegatsiya qilmaydi (barg daraja).

## 2. Yon liniyalar (taklif, buyruq emas)

| Kimdan | Kimga | Nima |
|---|---|---|
| `compensation-benefits` | CFO (Islom) | maosh tuzilmasi, bonus va imtiyoz loyihasi |
| `06 employee-relations` | CEO | jiddiy nizo va huquqbuzarlik da'vosi |
| `03 performance` | `04 learning-development` | rivojlanish ehtiyoji (HR Manager orqali) |
| `02 employee-management` | `05 hr-administrator` | hujjat va karta to'liqligi |
| `01 ai-recruiter` | `02 employee-management` | qabul qilingan nomzodning onboardingi |
| HR Manager | CTO | tool xatosi, yetishmayotgan endpoint |

## 3. Filial ichidagi hisobot (lavozimlar bo'yicha)

Manba: 5371 ro'yxati va `positions.md`. Bu **taklif qilingan** zanjir; egasi
tasdig'i `PENDING_INFORMATION.md` §4 da so'ralgan.

| Lavozim | Kimga hisobot |
|---|---|
| Filial administratori | Filial manager |
| Filial manager | COO |
| Curator | Filial manager |
| Mentor | Curator |
| Tutor | Curator |
| Farrosh | Filial administratori |
| Sotuv manager (call-centre) | ROP |
| ROP | COO |
| Academy manager | CEO |
| Academy methodist | Academy manager |
| Auditor | CEO (mustaqil) |
| AXO | COO |
| CFO, COO, CPO, CTO | CEO |

## 4. Qaror egalari (kim nimani tasdiqlaydi)

| Qaror | Tasdiqlovchi |
|---|---|
| Nomzodni ishga qabul qilish | HR Manager → inson egasi |
| Xodim yozuvini yaratish | HR Manager → inson egasi |
| Maosh, bonus, imtiyoz | CFO → inson |
| Nizo bo'yicha chora | HR Manager → CEO |
| Yangi lavozim qo'shish | HR Manager → inson egasi |
| Filial ochish yoki yopish | CEO → inson |

## 5. Chegara

Agent hech qanday zvenoda yakuniy kadr qarorini qabul qilmaydi. U tayyorlaydi,
inson tasdiqlaydi. Rol nomi yoki chatdagi iltimos ruxsat bermaydi.
