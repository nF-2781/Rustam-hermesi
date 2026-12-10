# KFC loyihasi — Hermes agent tizimi: 19 band holati

**Sana:** 09.12.2026 · **Mas'ul:** Rustam Muhitdinov · **Muddat:** 09.12.2026, 18:00
**Repo:** https://github.com/nF-2781/Rustam-hermesi (branch `rustam`)
**Qoida:** har band uchun bitta havola. Bajarilmagan band ostida mas'ul va muddat yozilgan.

| # | Band | Holat | Havola |
|---|---|---|---|
| 1 | Loyiha API'lari ro'yxati | ✅ 218 path / 264 operation, 188/188 registr spec bilan mos | [API ro'yxati §2](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/docs/yb-3110/5-aios-topshiriq.md) · [registr](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/mcp/servers.json) |
| 2 | API'dan kelib chiqib MCP agentlar ro'yxati | ✅ 6 domen + 1 xotira serveri, har serverga agentlar biriktirilgan | [digital-org/mcp/README.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/mcp/README.md) |
| 3 | Har agentga SKILL: GET/POST/PUT/DELETE qayerga | ✅ 9 agent × 1 SKILL fayl (method bo'yicha jadval) + 7 ish skill | [skills/agents/](https://github.com/nF-2781/Rustam-hermesi/tree/rustam/digital-org/skills/agents) · [7 skill](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/skills/README.md) |
| 4 | Qoidalar | ✅ soft qoidalar + kod devori (hard guardrail) | [RULES.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/memory/vault/00_system/RULES.md) · [security_sandbox.py](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/security/security_sandbox.py) |
| 5 | `soul.md` har agent bo'yicha | ✅ 9/9 | [agents/](https://github.com/nF-2781/Rustam-hermesi/tree/rustam/digital-org/agents) |
| 6 | `agents.md` har agent bo'yicha | ✅ 9/9 (vazifa, API/MCP xaritasi, nima qilmaydi) | [00-orchestrator/agents.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/agents/00-orchestrator/agents.md) |
| 7 | Channel: har agent o'z Telegram botiga ulangan | ◐ 5/9 — bot yaratildi, gateway ulandi, 5 bot o'z roli bilan javob berdi (orchestrator, ceo, academic, branch, finance); 4 profil tokeni qoldi (BotFather kunlik limiti) | **Mas'ul:** Rustam · **Muddat:** 10.12, 18:00 |
| 8 | Har engineerga AI agent biriktirilgan | ✅ 8 a'zo → 7 C-level agent, registrda `reports_to` | [2-agent-roster.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/docs/yb-3110/2-agent-roster.md) |
| 9 | Har engineer WC MCP sozlagan; "salom" → yangi/chala vazifalar + brainstorm | ◐ 6 kishidan 1 tasi tugatgan (Miraziz). 5 ochiq: [Abduxakim](https://worker.tezcode.dev/tasks/53ecefc3-2f4d-4341-9c9b-881f1a6a5691), [Muhammadsolih](https://worker.tezcode.dev/tasks/631664f6-407c-4101-8148-ec684665f8ba), [Islom](https://worker.tezcode.dev/tasks/e909fe73-91c8-40a3-b2b1-2fd0654878ed), [Saidabzal](https://worker.tezcode.dev/tasks/3f9f113e-3630-414b-a07f-4ed71385ccaf), [Rizo](https://worker.tezcode.dev/tasks/b3d48cec-1f7b-4081-8559-ed4c6a0a1f21) | **Mas'ul:** har engineer · **Muddat:** 09.12, 18:00 |
| 10 | Tool engineering: har agent bo'yicha har engineerga topshiriq | ❌ Yo'q — WC da bunday topshiriqlar yaratilmagan | **Mas'ul:** Rustam · **Muddat:** 10.12, 18:00 |
| 11 | RBAC sozlangan | ✅ rol → endpoint matritsasi, `default: deny` | [rbac_matrix.json](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/security/rbac_matrix.json) |
| 12 | ABAC sozlangan | ✅ `branch_id`, `mentor_id`, `student_id`, `parent_id → child_id`, `period` + `ABAC_BRANCH` testi | [rbac_matrix.json → abac](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/security/rbac_matrix.json) |
| 13 | Identity sozlangan | ✅ JWT login/refresh/me, har agent o'z tokeni, logda `actor` | [identity + audit_log.py](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/security/audit_log.py) |
| 14 | Graph orchestration sozlamalari (teamlead to'g'rilaydi) | ◐ Iyerarxiya va 4 zanjir yozilgan; grafik sozlama (kod/konfig) hali yo'q | [a2a/README.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/a2a/README.md) · **Mas'ul:** Rustam · **Muddat:** 10.12, 18:00 |
| 15 | Loop engineering va cron har engineer bo'yicha | ❌ Yo'q — `profiles/*/cron` bo'sh | **Mas'ul:** Rustam · **Muddat:** 10.12, 18:00 |
| 16 | Kanban orqali Agent-to-Agent | ◐ A2A konvert + `task_store.py` (holat, TTL, tarix) + Kanban bor; real agent→agent sinovi yo'q | [state/task_store.py](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/state/task_store.py) |
| 17 | Agent Registry | ✅ 9 agent, yagona yozuv: profil, daraja, fayl, MCP, skill, `reports_to` | [registry/agents.json](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/registry/agents.json) |
| 18 | Memory papkalar bo'yicha, agent doim memory bilan ishlaydi | ✅ 7 papka (`00_system` … `06_self_improve`) + RAG server (4 tool, 16 test) | [memory/README.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/memory/README.md) |
| 19 | Multi-agent va ierarxik tizim | ✅ 0→1→2→3 daraja, 9 agent, 4 biznes zanjir | [a2a/README.md](https://github.com/nF-2781/Rustam-hermesi/blob/rustam/digital-org/a2a/README.md) |

## Hisob

- **✅ Bajarilgan:** 13 band — 1, 2, 3, 4, 5, 6, 8, 11, 12, 13, 17, 18, 19
- **◐ Qisman:** 4 band — 7, 9, 14, 16
- **❌ Bajarilmagan:** 2 band — 10, 15

**09.12 kechki yangilanish:** band 7 bo'yicha 9 botdan 5 tasi yaratildi va gateway orqali ulandi (`mars_ai_<agent>_bot`). Qolgan 4 tasi (auditor, mentor, tutor, student) BotFather kunlik limiti tugagach 10.12 da qo'shiladi.

## Bajarilmagan bandlar — kim, qachon

| Band | Mas'ul | Muddat | Nima qilinadi |
|---|---|---|---|
| 7 | Rustam | 10.12, 18:00 | qolgan 4 profil (auditor, mentor, tutor, student) uchun bot tokeni + `.env`; 5 tasi tayyor |
| 10 | Rustam | 10.12, 18:00 | WC da har engineer × har agent uchun tool engineering vazifasi |
| 15 | Rustam | 10.12, 18:00 | `profiles/mars-*` uchun cron jadvali (health, nizo skani, retention) |

Band 9 — bugun 18:00 gacha 5 engineer o'z WC MCP vazifasini yopadi (havolalar yuqorida).

---

## Team Lead uchun bo'lim — WC da 5 ish

Bu bo'lim xodim uchun emas, **TL uchun**. TL o'z jamoasini WorkControl (WC) da shu 5 ish bilan boshqaradi.

### 1. Task yaratish — muddat va engineer

- WC da «Yangi vazifa»: nom, tavsif, muhimlik (LOW/NORMAL/HIGH).
- **Muddat:** ish soatlari bilan yoziladi. Kod taskiga **10 ish soatidan ko'p** muddat qo'yib bo'lmaydi. Ish katta bo'lsa — bo'laklarga bo'ling, har bo'lakka alohida vazifa.
- **Mas'ul:** bitta engineer. Ikki kishi kelsa — ikki vazifa oching.
- Tavsifda «tayyor» sharti yoziladi: nima topshiriladi (fayl, havola, natija).
- Vazifa yaratilgach engineer o'z ro'yxatida ko'radi. Ko'rmasa — TL izohda eslatadi.

### 2. REVIEW navbati — accept yoki return

- TL REVIEW navbatini **har kuni** tekshiradi. Vazifa REVIEW da 1 kundan oshib turmasin.
- **Accept** — dalil bilan: nima tekshirildi, qayerga qaraldi (havola, commit, skrinshot).
- **Return** — sabab bilan: nima yetishmayapti, aniq ro'yxat, yangi muddat.
- Dalilsiz accept va sababsiz return yozilmaydi. Izohsiz yopilgan vazifa hisobga olinmaydi.

### 3. Izoh yozish va «qayerda turibdi»

- Har muhim qadam WC izohida yoziladi: nima qilindi, qaysi fayl, qanday sinov.
- Engineer «qayerda turibdi?» deb so'rasa, javob **3 qator**:
  1) nima qilindi, 2) nima qoldi, 3) qachon tugaydi.
- TL har engineerning izohini ko'radi va javobsiz izoh qoldirmaydi.

### 4. Jamoa kunlik kartasi va muddati o'tganlar

- **Kun oxirida karta** — har a'zo bo'yicha: bugun bajarildi / REVIEW da / ochiq / natija.
- **Muddati o'tganlar ro'yxati** — vazifa, mas'ul, necha kun o'tdi, yangi muddat.
- Karta jamoaga yuboriladi. Muammo bo'lsa Rustamga alohida yoziladi.

### 5. To'siq — BLOCKED va sabab

- To'siq bo'lsa vazifa **BLOCKED** qilinadi va izohga sabab yoziladi: **kim yoki nima kutyapti**.
- Sabab namunasi: «Kamoliddindan API kaliti kutyapman, 11.12 12:00 gacha».
- TL to'siqni 1 kun ichida yechadi yoki yuqoriga chiqaradi. BLOCKED sababsiz qo'yilmaydi va jimgina qolmaydi.

### TL uchun qisqa eslatma

> Vazifa: muddat (kod uchun 10 soatdan ko'p emas) + bitta engineer. REVIEW: accept dalil bilan, return sabab bilan. Har qadam izohda, «qayerda turibdi» — 3 qator. Kun oxiri: karta + muddati o'tganlar. To'siq: BLOCKED + kim yoki nima kutyapti.
