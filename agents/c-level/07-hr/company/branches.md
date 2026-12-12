# MARS — Branches

Faqat tasdiqlangan filiallar. Ro'yxatda yo'q filial **o'ylab topilmaydi**.

## 1. Tasdiqlangan filiallar

| Filial ID | Nomi | Holat | Manba |
|---|---|---|---|
| `B-TEST` | Test Branch | Test / sinov filiali | `docs/yb-3110/0-topshiriq-hisoboti.md` (`coo_branch_context` → `Test Branch`), `docs/yb-3110/6-hr-topshiriq.md` |

`B-TEST` — sinov yozuvlari uchun ishlatiladigan yagona filial belgisi.
Agent test topshirig'ida faqat shu filialni ishlatadi.

## 2. Filial atributlari (sxema)

| Maydon | Tur | Majburiy | Izoh |
|---|---|---|---|
| `branch_id` | string | ✅ | `B-TEST` shakli, katta harf va `-` |
| `name` | string | ✅ | Ko'rsatiladigan nom |
| `status` | enum | ✅ | `test` / `active` / `archived` |
| `address` | string | ⬜ | Test uchun: `Test shahar, Test ko'chasi N` |
| `manager_id` | string | ⬜ | `branch_manager` — filialga bitta |

## 3. Qoidalar

1. Har filialda **bitta** `branch_manager` va **bitta** `rop_callcenter`.
   Bu cheklov yangi xodim qo'shishda tekshiriladi.
2. Filial chegarasi (ABAC): agent faqat autentifikatsiya qilingan filial resursini
   ko'radi. Boshqa filialga yozish — `ABAC_BRANCH`, rad etiladi.
3. Yangi filial faqat egasi tasdig'i bilan qo'shiladi.
4. Test yozuvi production filial belgisi bilan yaratilmaydi.

## 4. Noma'lum

Production filiallar ro'yxati (nom, ID, manzil, menejer) repo'da **tasdiqlanmagan**.
Ular `PENDING_INFORMATION.md` §2 da so'ralgan. Tasdiqlanmaguncha agent filial nomini
o'zi to'qimaydi va "barcha filiallar" haqida xulosa chiqarmaydi.
