# CMO API Contracts

## Verified MCP Integration (`mars_lms`)

`mars-cmo` and `enrollment-analyst` operate strictly read-only through the shared stdio MCP server `mcp-servers/mars_lms/server.py`. Credentials remain in local `.env` (never committed).

| MCP Tool | Parameters | Backend Endpoint | Verified Scope and Limits |
|---|---|---|---|
| `lms_login` | `phone`, `password`, `role`, `force` | `POST /api/auth/login` | Authenticates branch session in memory; defaults to `.env` credentials. |
| `lms_context` | none | `GET /api/branch/me`, `GET /api/branch/overview` | Returns current branch metadata and overview counts within token scope. |
| `new_student_followup` | `days` (1–180), `limit` | `GET /api/branch/students`, `GET /api/branch/overview` | Returns recent students with missing group assignment or missing first payment; partial/incomplete subset only, not total cohort conversion. |
| `get_pending_approvals` | none | `GET /api/branch/status-requests?status=pending`, `GET /api/branch/waitlist?status=waiting` | Snapshot of pending status requests and waiting-list entries. Raw rows include PII (`fullname`, `phone`) that must be stripped before reporting. |
| `list_students` | `search`, `group_id`, `only_debtors`, `limit`, `offset` | `GET /api/branch/students` | Paginated branch students with group and debt status. Use internal IDs and aggregate counts only. |
| `get_payments` | `page`, `limit`, `month` | `GET /api/branch/payments` | Paginated recorded payments (`YYYY-MM`). Does not supply ad attribution or CAC. |
| `c_level_delegation_plan` | `parent_id`, `child_ids`, `task`, ... | local registry (`agents/c-level/registry.json`) | Builds `delegate_task` context for `enrollment-analyst`. Planning only; wait for child completion. |

## Explicit Data Gaps (Unavailable in `mars_lms`)

- Ad platform spend, impressions, clicks, UTM attribution, CAC and ROAS.
- Full-funnel lead denominator (unregistered inquiries / external CRM leads).
- Automated Telegram/SMS/email sending or LMS write/enrollment endpoints.
- Parent NPS survey / external Google or Yandex Maps reviews.

## Privacy and Read-Only Guarantees

- Strict read-only: no LMS mutations (`POST`/`PUT`/`DELETE` except `POST /api/auth/login`).
- No PII in outputs: omit student/parent names, phones, emails and addresses; use internal IDs and aggregates.
- Source traceability: every reported number must carry tool name, branch scope, time window and coverage.
