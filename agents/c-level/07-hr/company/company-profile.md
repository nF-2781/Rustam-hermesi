# MARS — Company Profile

Bu fayl faqat **repozitoriyda tekshirilgan** ma'lumotlarni saqlaydi. Manba har
qatorda ko'rsatilgan. Manba yo'q ma'lumot bu faylga yozilmaydi —
u `PENDING_INFORMATION.md` ga tushadi.

## 1. Kompaniya nomi va faoliyati

| Maydon | Qiymat | Manba |
|---|---|---|
| Nomi | MARS | `docs/yb-3110/1-lms-context.md` |
| Faoliyat | Ta'lim markazi tarmog'i; LMS (o'quv boshqaruv tizimi) asosida ishlaydi | `docs/yb-3110/1-lms-context.md`, `2-agent-roster.md` |
| Tizim | MARS LMS SaaS — JWT autentifikatsiya, filial izolyatsiyasi, 264 API operatsiya | `docs/yb-3110/5-aios-topshiriq.md` |
| Agent qatlami | MARS AIOS — C-level agentlar va sub-agentlar | `agents/c-level/registry.json` |
| Test muhiti | Test filiali va test ma'lumot; production izolyatsiya qilinadi | `docs/yb-3110/6-hr-topshiriq.md` §7 |

## 2. Texnik ekotizim (tekshirilgan repolar)

| Tizim | Vazifa | Manba |
|---|---|---|
| `mars-backend` | LMS backend: filial, moliya, davomat, uy vazifasi API | `docs/yb-3110/1-lms-context.md` |
| `mars-admin` | Admin panel: filial, guruh, o'quvchi, moliya | `docs/yb-3110/1-lms-context.md` |
| `mars-branch-manager` | Filial menejeri paneli | `docs/yb-3110/1-lms-context.md` |
| `mars_lms` MCP server | Agentlar uchun yagona backend kirish nuqtasi | `mcp-servers/mars_lms/`, `agents/c-level/runtime.md` |

## 3. C-level tuzilma (registry bo'yicha tasdiqlangan)

| Rol | Agent ID | Egasi | Hisobot |
|---|---|---|---|
| CEO | `mars-ceo` | Rustam (@rustam106) | — |
| COO | `mars-coo` | Kamollidin (@k_mukhamedov) | CEO |
| CFO | `mars-cfo` | Islom (@vxrnox) | CEO |
| CTO | `mars-cto` | Saidabzal (@Saidabza1) | CEO |
| CMO | `mars-cmo` | Muhammadrizo (@rizo_x7k) | CEO |
| CPO | `mars-cpo` | Miraziz (@miraziz_017) | CEO |
| HR | `mars-hr` | Muhammadali (Chihuahua) | CEO |

Manba: `agents/c-level/registry.json`, `agents/README.md`.

## 4. HR bo'limi (2026-12-12 dan)

HR Manager (`mars-hr`) + 7 sub-agent. Tuzilma: `reporting-structure.md`.
Vazifalar: `agents.md`. Bu tuzilma 5371-xabardagi 11 bandli modelni qamraydi;
farqlar `PENDING_INFORMATION.md` da yozilgan.

## 5. Ish sharti (tasdiqlangan qism)

| Maydon | Holat | Manba |
|---|---|---|
| Ish grafigi | Tasdiqlangan umumiy grafik hujjati yo'q | — |
| Maosh siyosati | Tasdiqlangan maosh tuzilmasi repo'da yo'q | — |
| Filiallar ro'yxati | Faqat test filial tasdiqlangan | `branches.md` |
| Xodim maydonlari | 13 maydon, 5371 talabi bo'yicha | `employee-schema.md` |

Maosh, grafik va real filial ro'yxati **taxmin qilinmaydi**. Ular egasi yoki CFO
tomonidan tasdiqlangach shu faylga qo'shiladi.
