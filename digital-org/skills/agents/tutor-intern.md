# SKILL — Tutor & Intern (`mars-ai-tutor`)

**Daraja:** 3 · **Filial chegarasi:** ha — faqat o'z `branchId`
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-mentor`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/api/tutor-bookings/tutors`<br>`/api/tutor-bookings/my`<br>`/api/tutor-bookings/workspace`<br>`/api/intern/profile`<br>`/api/intern/tasks`<br>`/api/intern/grades`<br>`/api/intern/attendance`<br>`/api/intern/balance`<br>`/api/intern/space`<br>`/api/intern/leaderboard` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/api/tutor-bookings`<br>`/api/intern/tasks/{id}/submit`<br>`/api/intern/attendance/check-in`<br>`/api/intern/attendance/check-out`<br>`/api/intern/space/quests/{key}/claim` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/api/tutor-bookings/{id}/status` | qismiy o'zgartirish — sabab (`reason`) majburiy |

## Rad etilgan (deny)

- `DELETE /api/tutor-bookings/{id} (darsga < 1 soat)`
- `/api/finance/*`
- `/api/branch/groups`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.tutor-intern`.
