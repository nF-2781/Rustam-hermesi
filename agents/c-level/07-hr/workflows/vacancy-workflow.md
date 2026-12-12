# Vacancy creation workflow

Batch 2, 2026-12-12. Implementation: `mcp-servers/mars_hr/` (tool `hr_vacancy_request`).
Test data only. No MARS production database is read or written.

## 1. Input

Branch manager writes a plain message:

> Chilonzorga 2 ta mentor kerak.

HR Manager extracts three fields and asks for the rest:

| Field | Source | Rule |
|---|---|---|
| Position | text, matched against `company/positions.md` | must exist and be `approved` |
| Branch | text, matched against `company/branches.md` + test fixture | must exist and be `test` |
| Required count | `N ta` | positive integer, 1–50 |
| Requirements | requester | each item is `{uz, ru}`; no invention |
| Salary range | requester (optional) | `{min, max, currency}`; min ≤ max; UZS only |
| Employment type | requester (optional) | `full_time` / `part_time` / `contract` / `internship` |
| Experience | requester (optional) | needs `experience_source`; otherwise rejected |
| Contact | requester (optional) | printed only when confirmed |

Missing requirements are never filled in by the agent. The tool answers
`CLARIFICATION_REQUIRED` or `VALIDATION_FAILED` with the exact field.

## 2. Vacancy card

```json
{
  "vacancy_id": "VAC-TEST-20261212-0001",
  "position": {"role_id": "mentor", "title": "Mentor", "title_ru": "Ментор"},
  "branch": {"branch_id": "B-TEST-CHILONZOR", "name": "Chilonzor", "status": "test"},
  "required_count": 2,
  "requirements": [{"uz": "...", "ru": "..."}],
  "salary_range": null,
  "employment_type": "full_time",
  "experience_requirements": null,
  "status": "DRAFT",
  "created_date": "2026-12-12",
  "requested_by": "branch-manager-chilonzor",
  "created_by": "mars-hr",
  "test_mode": true
}
```

`salary_range: null` means "not specified". The announcement then has no salary
line at all — it is not written as "kelishiladi" or with an invented number.

Unique ID: `VAC-TEST-<YYYYMMDD>-<0001..>`, counter kept in the local state file.

## 3. Status machine

```
DRAFT → PENDING_APPROVAL → APPROVED → ANNOUNCEMENT_READY → PUBLISHED
   ↘──────────────────────────────────────────────→ FAILED / CANCELLED
```

| Status | Set by | Meaning |
|---|---|---|
| `DRAFT` | `hr_vacancy_request` | card created, not validated |
| `PENDING_APPROVAL` | `hr_vacancy_validate` | validation passed |
| `APPROVED` | `hr_vacancy_approve` (HR Manager only) | recruiter may write announcements |
| `ANNOUNCEMENT_READY` | `hr_recruiter_announcements` | uz + ru ready, fact check passed |
| `PUBLISHED` | `hr_telegram_publish` | TEST group publication saved |
| `FAILED` | validation, announcement or Telegram error | reason in `last_error` and history |
| `CANCELLED` | HR Manager | closed without publication |

Every change adds an entry to `history` (status, actor, date, note).

## 4. Validation and access rules

| Rule | Error code |
|---|---|
| Position not in company knowledge | `POSITION_NOT_FOUND` |
| Branch not in company knowledge | `BRANCH_NOT_FOUND` |
| Branch is not a test branch | `PRODUCTION_BRANCH_FORBIDDEN` |
| Branch manager requests another branch | `ABAC_BRANCH` |
| Role is not branch manager or HR Manager | `REQUESTER_UNAUTHORIZED` |
| Count is 0, negative, boolean or text | `INVALID_COUNT` |
| Requirements empty or without `uz` | `REQUIREMENTS_MISSING` / `REQUIREMENT_INVALID` |
| Salary min > max, non-integer or currency ≠ UZS | `INVALID_SALARY_RANGE` |
| Experience without a source | `EXPERIENCE_UNSOURCED` |
| Non-HR role approves | `APPROVER_UNAUTHORIZED` |

Read: HR Manager sees all vacancies; branch manager sees only own branch;
AI-Recruiter works only on `APPROVED` cards.

## 5. Storage

`mcp-servers/mars_hr/state/workflow_state.json` (env `MARS_HR_STATE_DIR`).
The directory is git-ignored and local. It never contains production records.
