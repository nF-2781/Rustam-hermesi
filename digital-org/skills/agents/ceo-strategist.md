# SKILL — CEO Strategist (`mars-ai-ceo`)

**Daraja:** 1 · **Filial chegarasi:** yo'q — global o'qiydi
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-finance`, `mcp-mars-analytics`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/branch`<br>`/api/finance/owner/*`<br>`/api/finance/overview`<br>`/api/finance/reports/*`<br>`/api/ai/analytics/*`<br>`/api/branch/feature-analytics` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/branch/create (faqat inson tasdig'i bilan)` | yaratish — guardrail: `security_sandbox.check()` |

## Rad etilgan (deny)

- `DELETE /*`
- `POST /api/finance/payments`
- `PATCH /api/finance/salaries/*/status`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.ceo-strategist`.
