# Test scenarios (Batch 2)

Offline. No backend request, no real Telegram traffic, no production data.
Run from the repository root:

```bash
mcp-servers/mars_lms/.venv/Scripts/python.exe -m unittest discover -s mcp-servers/mars_hr/tests -p "test_*.py" -v
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/scenario.py
```

Result on 2026-12-12: **23 tests, 0 failures** (22 workflow + 1 real stdio test).

## 1. The 16 required cases

| # | Case | Test |
|---|---|---|
| 1 | Branch manager sends a vacancy request | `test_01_manager_request_creates_draft` |
| 2 | HR Manager accepts the request | `test_02_hr_manager_accepts_request` |
| 3 | Vacancy card is created | `test_03_vacancy_card_has_all_required_fields` |
| 4 | Wrong position → validation error | `test_04_invalid_position_is_rejected` |
| 5 | Missing branch → error | `test_05_missing_branch_is_rejected` |
| 6 | Wrong headcount → error | `test_06_invalid_headcount_is_rejected` |
| 7 | No salary → announcement without salary | `test_07_no_salary_means_no_salary_in_announcement` |
| 8 | Uzbek announcement created | `test_08_uzbek_announcement_sections` |
| 9 | Russian announcement created | `test_09_russian_announcement_sections` |
| 10 | Facts match between languages | `test_10_language_facts_must_match` |
| 11 | Unapproved vacancy is not published | `test_11_unapproved_vacancy_is_not_published` |
| 12 | Production group is blocked | `test_12_production_group_is_blocked` |
| 13 | TEST group send works | `test_13_test_group_publication_records_metadata` |
| 14 | Telegram API error handled | `test_14_telegram_errors_are_mapped` |
| 15 | Duplicate publication blocked | `test_15_duplicate_publication_is_blocked` |
| 16 | HR Manager gets the final report | `test_16_hr_manager_receives_final_report` |

Guard tests: `ABAC_BRANCH`, requester role, salary range order, clarification
request, experience source, and a full `run` that stops at `CONFIG_MISSING`.

`test_stdio_server.py` starts the real MCP server over stdio, checks the nine
tools, runs the chain and reads the card and the report back.

## 2. Test data

| Item | Value | Note |
|---|---|---|
| Request | `Chilonzorga 2 ta mentor kerak.` | Batch 2 example |
| Branch | `B-TEST-CHILONZOR` / `Chilonzor` | synthetic test fixture, not real MARS data |
| Position | `mentor` / `Mentor` | real entry from `company/positions.md` |
| Count | 2 | |
| Salary | absent | announcement has no salary line |
| Chat | `-1001234567890` | mock allow-listed TEST id |
| Blocked chat | `-1009876543210` | production-block test |

The fixture file is `mcp-servers/mars_hr/fixtures/test_company.json` and every
entry is marked `synthetic: true`. The announcement prints `(test filiali)`.

## 3. Evidence

`evidence/hr-recruitment-2026-12-12/`:

| File | Content |
|---|---|
| `conversation.md`, `conversation.json` | real transcript of the scenario run |
| `conversation.html` | chat rendering used for screenshot 1 |
| `screenshot-1-conversation.png` | rendering of that transcript |
| `announcement-uz.txt`, `announcement-ru.txt` | exact generated texts |
| `hr-manager-report.md` | report from the run |
| `test-run.txt` | captured test output |
| `README.md` | what is proven and what is blocked |

Screenshot 2 (real Telegram group) is **BLOCKED**: no bot token, no TEST group
id. See `PENDING_CONFIGURATION.md`. No fake Telegram screenshot is stored.
