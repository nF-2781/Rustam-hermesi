# SKILL — Mentor Assistant (`mars-ai-mentor`)

**Daraja:** 3 · **Filial chegarasi:** ha — faqat o'z `branchId`
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-mentor`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/mentor/me`<br>`/api/mentor/groups`<br>`/api/mentor/lessons`<br>`/api/mentor/attendance`<br>`/api/mentor/homework`<br>`/api/mentor/extra-lessons`<br>`/api/mentor/earnings`<br>`/api/mentor/notifications` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/mentor/lessons`<br>`/api/mentor/attendance`<br>`/api/mentor/homework`<br>`/api/mentor/code-compare`<br>`/api/mentor/test-cases/run`<br>`/api/mentor/substitutions/request` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/api/mentor/lessons/{id}/reschedule` | qismiy o'zgartirish — sabab (`reason`) majburiy |

## Rad etilgan (deny)

- `/api/finance/*`
- `POST /api/branch/attendance/{id}/resolve`
- `/api/branch/students`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.mentor-assistant`.
