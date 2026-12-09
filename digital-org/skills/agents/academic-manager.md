# SKILL — Academic Manager (`mars-ai-academic`)

**Daraja:** 2 · **Filial chegarasi:** ha — faqat o'z `branchId`
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-branch`, `mcp-mars-analytics`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/branch/demand-stats`<br>`/api/branch/waitlist`<br>`/api/branch/workload-planning`<br>`/api/branch/courses`<br>`/api/branch/mentors`<br>`/api/branch/directions`<br>`/api/branch/curriculum-topic-analytics`<br>`/api/ai/analytics/student-performance`<br>`/api/branch/attendance-risks`<br>`/api/branch/inactive-students`<br>`/api/branch/feature-feedback` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/branch/directions`<br>`/api/branch/attendance-risks/{id}/resolve`<br>`/api/branch/feature-feedback` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/api/branch/curriculum-topic-review (tavsiya)`<br>`/api/branch/feature-feedback` | qismiy o'zgartirish — sabab (`reason`) majburiy |

## Rad etilgan (deny)

- `POST /api/branch/groups`
- `POST /api/branch/payments`
- `/api/finance/*`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.academic-manager`.
