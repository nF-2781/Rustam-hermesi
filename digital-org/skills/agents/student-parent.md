# SKILL — Student & Parent (`mars-ai-student`)

**Daraja:** 3 · **Filial chegarasi:** yo'q — global o'qiydi
**MCP serverlar:** `mcp-mars-auth`, `mcp-mars-portal`, `mcp-obsidian-rag`, `mcp-obsidian-rag` (o'z papkasi)
**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.
Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.

## Qayerga qaysi method bilan so'rov yuboradi

| Method | Endpointlar | Izoh |
|---|---|---|
| **GET** | `/students/me/*`<br>`/api/student-portal/*`<br>`/api/student`<br>`/api/payments (GET)`<br>`/api/parent/me`<br>`/api/parent/children/*`<br>`/parents/{parentId}/children/*` | o'qish — davr (`period`) yoki `date` majburiy |
| **POST** | `/students/me/attendance/{id}/respond`<br>`/students/me/homework/{id}/submit`<br>`/students/me/homework/{id}/resubmit`<br>`/students/me/space/checkin`<br>`/students/me/space/quests/{key}/claim`<br>`/students/me/extra-lessons/{id}/book` | yaratish — guardrail: `security_sandbox.check()` |
| **PATCH** | `/students/me/homework/{id}/submission`<br>`/students/me/notifications/{id}/read` | qismiy o'zgartirish — sabab (`reason`) majburiy |

## Rad etilgan (deny)

- `/api/finance/*`
- `/api/branch/*`
- `/api/mentor/*`
- `boshqa o'quvchi ID`

## To'xtash sharti

1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.
2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.
3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.
4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.
5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.

## Natija

Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.
Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).

Manba: `digital-org/security/rbac_matrix.json` → `agents.student-parent`.
