# SKILL — Branch Manager (`mars-ai-branch`)

**Daraja:** 2 · **Filial chegarasi:** ha — faqat o'z `branchId`
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-branch`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/branch/me`<br>`/api/branch/overview`<br>`/api/branch/groups`<br>`/api/branch/students`<br>`/api/branch/waitlist`<br>`/api/branch/noise-analytics`<br>`/api/branch/substitutions`<br>`/api/branch/admins`<br>`/api/branch/staff-accounts`<br>`/api/branch/parents`<br>`/api/branch/transfers` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/branch/groups`<br>`/api/branch/students`<br>`/api/branch/groups/{id}/students`<br>`/api/branch/waitlist/{id}/enroll`<br>`/api/branch/students/{id}/transfer`<br>`/api/branch/substitutions`<br>`/api/branch/staff-accounts` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/api/branch/groups`<br>`/api/workspace/groups/{id}/schedule`<br>`/api/branch/students`<br>`/api/branch/rooms/{id}/acoustics`<br>`/api/branch/staff-accounts` | qismiy o'zgartirish — sabab (`reason`) majburiy |
| **DELETE** | `/api/branch/students` | o'chirish — faqat inson tasdig'i bilan (odatda `deny`) |

## Rad etilgan (deny)

- `/api/finance/*`
- `POST /api/branch/payments`
- `POST /api/branch/expenses`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.branch-manager`.
