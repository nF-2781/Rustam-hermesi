# MARS C-Level Agents

Mars jamoasining 7 ta C-level agenti. Har bir agent **ikki fayldan** iborat:

| Fayl | Nima yoziladi |
|---|---|
| `soul.md` | Agent **kim**: xarakter, til, ohang, nimaga javob beradi, chegaralari |
| `agents.md` | Agent **nima qiladi**: vazifalar, hisobot zanjiri, sub-agentlar, tool'lar, nima qilmaydi |

Barcha ta'riflar faqat `agents/c-level/` ichida. har bir rol papkasidagi `references/` ichidagi
eski (pre-kanonik) nusxalar faqat tarix uchun — ular ishlatilmaydi.

## Ierarxiya

```
CEO — mars-ceo  · Rustam (@rustam106)
├── COO — mars-coo  · Kamollidin (@k_mukhamedov)
│   ├── attendance-sentinel
│   ├── room-schedule-optimizer
│   └── sla-request-monitor
├── CFO — mars-cfo  · Islom (@vxrnox)
│   ├── debt-collector
│   └── cashier-reporter
├── CTO — mars-cto  · Saidabzal (@Saidabza1)
├── CMO — mars-cmo  · Muhammadrizo (@rizo_x7k)
│   └── enrollment-analyst
├── CPO — mars-cpo  · Miraziz (@miraziz_017)
│   ├── student-progress-auditor
│   └── product-analytics-analyst
├── HR — mars-hr  · Muhammadali (Chihuahua)
│   ├── ai-recruiter
│   ├── hr-specialist-employee-management
│   ├── hr-specialist-performance-management
│   ├── learning-development
│   ├── hr-administrator
│   ├── employee-relations
│   └── compensation-benefits
└── branch-audit-reviewer (CEO ning mustaqil auditori)
```

Mashina o'qiydigan to'liq ro'yxat (7 rol + 16 sub-agent, tool'lar, egalar):
[`agents/c-level/registry.json`](c-level/registry.json).

## Papkalar

| Rol | Profil | Papka | Egasi |
|---|---|---|---|
| CEO | `mars-ceo` | `c-level/01-ceo/` | Rustam (@rustam106) |
| COO | `mars-coo` | `c-level/02-coo/` | Kamollidin (@k_mukhamedov) |
| CFO | `mars-cfo` | `c-level/03-cfo/` | Islom (@vxrnox) |
| CTO | `mars-cto` | `c-level/04-cto/` | Saidabzal (@Saidabza1) |
| CMO | `mars-cmo` | `c-level/05-cmo/` | Muhammadrizo (@rizo_x7k) |
| CPO | `mars-cpo` | `c-level/06-cpo/` | **Miraziz (@miraziz_017)** |
| HR | `mars-hr` | `c-level/07-hr/` | Muhammadali (Chihuahua) |

`c-level/runtime.md` — barcha C-level agentlar uchun umumiy qoidalar (API semantikasi,
maxfiylik, delegatsiya chegaralari). Har bir `agents.md` shu faylga tayanadi.

## Holat

| Papka | Agent | Holat |
|---|---|---|
| `01-ceo/` | CEO | ✅ qabul — Rustam (o'zi yozgan) |
| `02-coo/` | COO | ✅ qabul — Kamollidin ishi birlashtirildi, Team Lead auditi o'tdi (23.11) |
| `03-cfo/` | CFO | ✅ birlashtirildi — Islom ishi (api-contracts, hierarchy, 2 sub-agent) |
| `04-cto/` | CTO | ✅ mazmun qabul (namuna — Rustam) + Saidabzal charteri |
| `05-cmo/` | CMO | skelet — Muhammadrizo o'zi yozadi/tasdiqlaydi |
| `06-cpo/` | CPO | skelet — Miraziz o'zi yozadi/tasdiqlaydi (Muhammadsolih chiqarilmoqda) |
| `07-hr/` | HR | to'ldirildi 12.12 — HR Manager + 7 sub-agent + `company/` bilim bazasi, egasi tasdig'i kutilmoqda |
| `07-hr/workflows/` | HR | Batch 2 — vakansiya kartasi, uz/ru e'lon, `mcp-servers/mars_hr` (Telegram TEST bloklangan: `PENDING_CONFIGURATION.md`) |

## O'rnatish va ishga tushirish

```bash
bash agents/install.sh                 # soul.md + agents.md → Hermes profil SOUL.md/AGENTS.md
bash agents/install.sh --check         # 7/7 tayyorligini ko'rsatadi
hermes -p mars-cfo chat                # o'z agentingiz bilan suhbat
```

Windows'da: `agents/install.py all --sync` va `agents/install.py all --check`.

Profil `profiles/mars-<rol>/` ichida yaratiladi: `SOUL.md`, `AGENTS.md`, `config.yaml`,
`profile.yaml`. `.env`, `auth.json`, sessiyalar va loglar git'ga tushmaydi.

## Qoidalar

- Har bir a'zo **o'z agentini o'zi** yozadi va tasdiqlaydi; boshqa agentning
  `soul.md` / `agents.md` ini o'zgartirmaydi.
- Har qanday moliyaviy yoki tashqi ta'sirli amal — faqat inson tasdig'i bilan.
- Sub-agentlar bitta daraja chuqurlikda delegatsiya qiladi; barg sub-agent qayta delegatsiya qilmaydi.
