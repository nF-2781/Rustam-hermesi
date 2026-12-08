# YB-3110 — 2-topshiriq: Agentlar taqsimoti (kim — qaysi agent)

**Jamoa:** Mars | **Topshiruvchi:** @bmt_430 | **Muddat:** 24.11.2026, 18:40
**Team Lead:** Rustam (@rustam106) — CEO agenti (`mars-ceo`)
**Holat:** 8 a'zo, 7 agent (CPO ikki kishida) — barcha fayl repo'da. Ustoz `ceo` va `cto` fayllarini qabul qilgan;
`coo` Kamollidin branchidagi ishi asosida birlashtirildi va **Team Lead o'z qabulidan o'tkazdi**
(23.11: 5 ta read-only tool + 3 sub-agent, jonli audit o'tdi); `cfo` Islom branchidan
birlashtirildi (24.11: 3 sub-agent, api-contracts, hierarchy); qolgan 3 rol fayli a'zo
**o'zi yozib/tasdiqlagach** hisobga olinadi (quyida belgilangan)

Har bir a'zoga bitta agent: jamoa **7 kishi**, agent ham **7 ta**.
Ierarxiya: **CEO → C-level → sub-agentlar**. Sub-agentlar keyingi darsda to'ldiriladi,
lekin har bir `agents.md` da ularning joyi allaqachon belgilangan.

## 1. Ierarxiya sxemasi

```
                     ┌────────────────────────────┐
                     │ CEO — `mars-ceo`           │
                     │ Rustam (@rustam106)        │
                     └─────────────┬──────────────┘
   ┌──────────┬──────────┬─────────┼─────────┬──────────┬──────────┐
   ▼          ▼          ▼         ▼         ▼          ▼
  COO        CFO        CTO       CMO       CPO        HR
```

## 2. Kim — qaysi agent

**Tartib — yuqoridan pastga:** 1 — eng yuqori (CEO), 7 — eng past (HR).

| # | A'zo | Telegram | GitHub | Agent (profil) | Lavozim | Asosiy savol |
|---|---|---|---|---|---|---|
| 1 | Rustam | @rustam106 | https://github.com/ahshdhdh | `mars-ceo` | **CEO** | "Filial bugun qanday ishlayapti va nima qilish kerak?" |
| 2 | Kamollidin | @k_mukhamedov | https://github.com/MukhamedovK | `mars-coo` | COO | "Operatsiya: davomat, uy vazifasi, jadval, tasdiqlar" |
| 3 | Islom | @vxrnox | https://github.com/muxsimovislom98-sketch | `mars-cfo` | CFO | "Pul: tushum, qarzdorlik, xarajat, qoldiq" |
| 4 | Saidabzal | @Saidabza1 | https://github.com/vmio75494-bot | `mars-cto` | CTO | "Platforma (MCP, backend, dashboard, agentlar) sog'lommi?" |
| 5 | Muhammadrizo | @rizo_x7k | https://github.com/rizo04684-sudo | `mars-cmo` | CMO | "O'sish: yangi o'quvchi, waitlist, murojaatlar" |
| 6 | Muhammadsolih | @muhammad_solih13 | https://github.com/muhammadsolihtolqinxojaev13-bot | `mars-cpo` | CPO — *chiqayotgan* | "Mahsulot: o'quvchi tajribasi, sifat, takliflar" |
| 7 | Miraziz | @miraziz_017 | https://github.com/ubaydullayevmiraziz2012-tech | `mars-cpo` | CPO — *yangi* | "Mahsulot: o'quvchi tajribasi, sifat, takliflar" |
| 8 | Muhammadali "Chihuahua" | Chihuahua | https://github.com/muhammadali850 | `mars-hr` | HR | "Odamlar: mentor yuklamasi, sifat, onboarding" |

> **Nega bitta lavozimga ikki kishi (CPO):** Muhammadsolih hozir amalda ishlamayapti;
> u qisqa muddatdan keyin jamoadan chiqariladi. O'rniga **Miraziz** (@miraziz_017,
> `mars-cpo`) qo'shildi. Miraziz chiqarish yakunlangach CPO'ning yagona egasi bo'ladi;
> shu vaqtgacha `agents/c-level/06-cpo/` fayllari ikkalasiga ham tegishli.

> **CEO — o'z jamoamizdan:** Rustam (@rustam106, https://github.com/ahshdhdh) — Team Lead.
> Boshqa jamoadan olingan `@jamkaILZ` bu hujjatdan butunlay olib tashlandi.
> **Ismlar + Telegram + GitHub** — yuqoridagi jadvalning 2–4-ustunlari.
> **Frontend manzillari** — `1-lms-context.md` §1 (8 repo + 8 deploy havolasi).
> **Parol holati** — almashtirildi; yangi qiymat repo'ga, hujjatga va chatga yozilmagan (`1-lms-context.md` §4).

## 3. Har bir agentning fayllari

```
agents/
  README.md              — ierarxiya, ishga tushirish qoidasi
  install.sh / install.py — soul.md + agents.md → Hermes profil SOUL.md
  c-level/
    registry.json        — 7 rol + 10 sub-agent: yagona mashina o'qiydigan ro'yxat
    runtime.md           — C-level uchun umumiy qoidalar (API, maxfiylik, delegatsiya)
    01-ceo/{soul,agents}.md + sub-agents/01-branch-audit-reviewer/  ← ✅ qabul (Rustam o'zi yozgan)
    02-coo/{soul,agents}.md + api-contracts.md + hierarchy.json + sub-agents/…
                          ← ✅ Kamollidin ishi (5 tool, 3 sub-agent) + Team Lead moslashi va jonli audit
    03-cfo/{soul,agents}.md + api-contracts.md + hierarchy.json + sub-agents/…
                          ← ✅ birlashtirildi: Islom ishi (real tool'lar, 2 sub-agent)
    04-cto/{soul,agents}.md + references/  ← Saidabzal tasdiqlaydi (namuna — Rustam)
    05-cmo/{soul,agents}.md                ← skelet: Muhammadrizo o'zi yozadi/tasdiqlaydi
    06-cpo/{soul,agents}.md                ← skelet: egasi Miraziz (@miraziz_017)
                                             (Muhammadsolih chiqarilmoqda, fayl unga o'tmaydi)
    07-hr/{soul,agents}.md                 ← skelet: Muhammadali o'zi yozadi/tasdiqlaydi
    references/          — eski (pre-kanonik) nusxalar, faqat tarix uchun
```

- `soul.md` — agent **kim**: xarakter, til, ohang, nimaga javob beradi, chegaralari.
- `agents.md` — agent **nima qiladi**: vazifalar, hisobot zanjiri, boshqaradigan
  sub-agentlar, ishlatadigan API/MCP tool'lar, ish zanjiri, **nima qilmaydi**.

> **Holat (halol):** repo'da 7 agentning fayli bor. `ceo` va `cto` ustoz tomonidan qabul
> qilingan; `coo` — Kamollidin branchidagi ish asosida birlashtirilgan va Team Lead o'z
> qabulidan o'tkazgan (23.11), `cfo` esa Islom branchidan birlashtirildi (24.11). Qolgan 3 rol
> fayli Team Lead yozgan **skelet** — a'zo o'zi o'qib,
> o'z ishiga moslab qayta yozmaguncha "bajarildi" hisoblanmaydi.
> Tartib: `git pull` → `agents/<rol>/` ni ochish → o'z nomidan yozish/tasdiqlash →
> `bash agents/install.sh` → `0-topshiriq-hisobrati.md` ga o'z qatorini yopish.

## 4. Hisobot zanjiri (rasmiy)

```
sub-agent  →  C-level  →  CEO (Rustam)  →  odam (topshiruvchi)
                          ↘  CTO (Saidabzal, texnik tasdiq: platforma o'zgarishlari)
Har qanday moliyaviy yoki tashqi ta'sirli amal → inson tasdig'i (CEO emas, ODAM)
```

## 5. Ishga tushirish (har bir a'zo o'z agenti bilan)

```bash
cd <repo>                                     # repo ildizi
bash agents/install.sh                        # 7 profilni yaratadi (bir marta)
bash agents/install.sh --check                # 7/7 tayyorligini ko'rsatadi
hermes -p mars-cfo chat                       # o'z agentingiz bilan suhbat
```

Profil yaratilgach `profiles/mars-cfo/` (yoki `~/.hermes/profiles/mars-cfo/`) ichida
o'z `SOUL.md`, `config.yaml`, `.env`, sessiyalari bo'ladi — boshqa agentlarnikiga aralashmaydi.

## 6. Tekshirish uchun topshiriladigan narsa

1. shu fayl (2-topshiriq) — kim qaysi agent;
2. `agents/*/soul.md` va `agents/*/agents.md` (7 ta agent);
3. `bash agents/install.sh --check` chiqishi (7/7 tayyor);
4. bitta agent bilan qilingan jonli suhbat namunasi (`hermes -p mars-cto chat` → agent o'zini va chegaralarini tanishtirdi) — to'liq matn `0-topshiriq-hisoboti.md` §7 da.

## 7. Kamollidin branchi birlashtirilgandan keyingi holat (08.12.2026)

`rustam` branchiga `kamoliddin` branchi to'liq birlashtirildi (30 commit, merge `99adcb5`).
Shundan keyin tuzilma va egalik quyidagicha yakuniy holatga keltirildi:

| Rol | Profil | Egasi (inson) | Manba fayl |
|---|---|---|---|
| CEO | `mars-ceo` | Rustam (@rustam106) | `agents/c-level/01-ceo/` |
| COO | `mars-coo` | Kamollidin (@k_mukhamedov) | `agents/c-level/02-coo/` |
| CFO | `mars-cfo` | Islom (@vxrnox) | `agents/c-level/03-cfo/` |
| CTO | `mars-cto` | Saidabzal (@Saidabza1) | `agents/c-level/04-cto/` |
| CMO | `mars-cmo` | Muhammadrizo (@rizo_x7k) | `agents/c-level/05-cmo/` |
| CPO | `mars-cpo` | **Miraziz (@miraziz_017)** | `agents/c-level/06-cpo/` |
| HR | `mars-hr` | Muhammadali "Chihuahua" | `agents/c-level/07-hr/` |

- Egalik **uch joyda bir xil**: `agents/c-level/registry.json`, rol fayllari
  (`soul.md` / `agents.md`), va tayyor Hermes profillari (`profiles/mars-*/SOUL.md`).
- Eski `coo/` va `cfo/` papkalari yangi tuzilmaga ko'chirilgani uchun o'chirildi;
  ularning nusxalari `agents/c-level/02-coo/references/` va `03-cfo/references/` ichida turadi.
- `docs/yb-3110/2-agent-roster.md` (shu fayl) va `0-topshiriq-hisoboti.md` — Team Lead
  versiyasi: 8 a'zo, 7 agent, CPO ikki kishida (Muhammadsolih chiqarilmoqda, Miraziz yangi).
