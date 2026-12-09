# SKILL — Finance & Payroll (`mars-ai-finance`)

**Daraja:** 2 · **Filial chegarasi:** ha — faqat o'z `branchId`
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-finance`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/finance/*`<br>`/api/branch/payments`<br>`/api/branch/expenses`<br>`/api/branch/debtors`<br>`/api/branch/status-requests`<br>`/api/ai/analytics/debtors-summary` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/finance/payments`<br>`/api/branch/payments`<br>`/api/branch/expenses`<br>`/api/branch/debtors` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/api/finance/payments`<br>`/api/branch/payments`<br>`/api/branch/expenses` | qismiy o'zgartirish — sabab (`reason`) majburiy |

## Rad etilgan (deny)

- `POST /api/payments (eski, bloklangan)`
- `POST/PATCH /api/branch/groups`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.finance-payroll`.
