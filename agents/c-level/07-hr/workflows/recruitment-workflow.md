# Recruitment workflow (Batch 2)

Chain implemented in `mcp-servers/mars_hr/workflow.py` and exposed as MCP tools
in `mcp-servers/mars_hr/server.py`.

```
Branch Manager request
        ↓   hr_vacancy_request              (mars-hr)
Request validation                         (HR Manager, company knowledge)
        ↓   hr_vacancy_validate
Vacancy card creation (DRAFT → PENDING_APPROVAL)
        ↓   hr_vacancy_approve              (HR Manager only)
Vacancy approval (APPROVED)
        ↓   hr_recruiter_announcements      (ai-recruiter)
Uzbek announcement + Russian announcement + fact check
        ↓   status ANNOUNCEMENT_READY
Test group validation (allow-list + TEST title + duplicate check)
        ↓   hr_telegram_publish             (ai-recruiter)
Telegram TEST publication (PUBLISHED, message_id saved)
        ↓   hr_vacancy_report               (mars-hr)
HR Manager report
```

One call runs the whole chain: `hr_recruitment_run`.

## 1. Ownership

| Step | Agent | Tool | Can stop the chain |
|---|---|---|---|
| Request intake | HR Manager `mars-hr` | `hr_vacancy_request` | yes (`CLARIFICATION_REQUIRED`) |
| Validation | HR Manager | `hr_vacancy_validate` | yes (`VALIDATION_FAILED`) |
| Approval | HR Manager | `hr_vacancy_approve` | yes (`APPROVER_UNAUTHORIZED`) |
| Announcements | AI-Recruiter `ai-recruiter` | `hr_recruiter_announcements` | yes (`TRANSLATION_REQUIRED`, `FACT_MISMATCH`) |
| Publication | AI-Recruiter | `hr_telegram_publish` | yes (`CONFIG_MISSING`, `PRODUCTION_CHAT_BLOCKED`, `DUPLICATE_PUBLICATION`) |
| Report | HR Manager | `hr_vacancy_report` | no |

Delegation stays one level: `mars-hr` → `ai-recruiter`. AI-Recruiter does not
delegate and does not hire. The HR Manager keeps every approval.

## 2. Announcement rules

- One source card → both languages. Facts are checked by `fact_check`:
  count, position, branch, salary presence, no phone number.
- Salary line exists only when `salary_range` is set by the requester.
- Contact line exists only when `contact` is confirmed; otherwise the text says
  the application goes through HR.
- Russian text is required per requirement item. A missing translation stops the
  chain (`TRANSLATION_REQUIRED`) — the agent does not machine-translate facts.
- Discrimination screening (age, gender, nationality, religion) blocks the text.
- Both texts end with the TEST marker (uz and ru).

## 3. Failure handling

| Code | Meaning | Card status |
|---|---|---|
| `CLARIFICATION_REQUIRED` | request lacks position/branch/count | none created |
| `VALIDATION_FAILED` | company knowledge or field rule failed | `FAILED` |
| `TRANSLATION_REQUIRED` | a requirement has no Russian text | `FAILED` |
| `FACT_MISMATCH` | uz/ru facts differ | `FAILED` |
| `INVALID_STATUS` | publication before approval/announcements | unchanged |
| `CONFIG_MISSING` | no bot token or TEST chat id | `ANNOUNCEMENT_READY` (publishable later) |
| `CHAT_NOT_ALLOWLISTED` | chat id outside the TEST allow-list | unchanged |
| `PRODUCTION_CHAT_BLOCKED` | blocked id or group title without TEST | unchanged |
| `DUPLICATE_PUBLICATION` | same vacancy + chat + version | unchanged |
| `BOT_PERMISSION_DENIED` / `RATE_LIMITED` / `NETWORK_TIMEOUT` | Telegram trouble | `FAILED` |

A blocked publication is never reported as sent.

## 4. Report

`hr_vacancy_report` returns markdown: vacancy id, position, branch, count, status,
salary presence, requester, publication metadata (chat, message_id, timestamp,
transport) and the full step history.

## 5. Files

| File | Role |
|---|---|
| `mcp-servers/mars_hr/vacancy.py` | card, validation, status machine |
| `mcp-servers/mars_hr/announcements.py` | uz/ru text and fact check |
| `mcp-servers/mars_hr/telegram.py` | TEST guard, transports, error map |
| `mcp-servers/mars_hr/workflow.py` | orchestration and report |
| `mcp-servers/mars_hr/server.py` | MCP tools (stdio) |
| `mcp-servers/mars_hr/tests/` | offline tests |
| `evidence/hr-recruitment-2026-12-12/` | test run evidence |
