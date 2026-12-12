# MARS HR MCP server (vacancy + recruitment)

Local, test-only workflow server for HR Manager and AI-Recruiter (Batch 2).
It does not connect to the MARS backend or a production database. Telegram use
is limited to one confirmed TEST group.

```
Hermes agent ──stdio──> server.py ──> workflow.py ──> telegram.py ──> TEST group only
                                    └─ company knowledge (agents/c-level/07-hr/company)
```

## Tools

| Tool | Step | Owner |
|---|---|---|
| `hr_vacancy_request` | manager message → DRAFT card | mars-hr |
| `hr_vacancy_validate` | knowledge + field validation → PENDING_APPROVAL | mars-hr |
| `hr_vacancy_approve` | HR Manager approval → APPROVED | mars-hr |
| `hr_recruiter_announcements` | uz + ru text + fact check → ANNOUNCEMENT_READY | ai-recruiter |
| `hr_telegram_publish` | TEST guard + send → PUBLISHED | ai-recruiter |
| `hr_vacancy_get` / `hr_vacancy_list` | read cards | both |
| `hr_vacancy_report` | final report | mars-hr |
| `hr_recruitment_run` | full chain in one call | mars-hr |

## Layout

| File | Role |
|---|---|
| `knowledge.py` | parses `company/*.md` tables, loads the test fixture |
| `vacancy.py` | card model, validation, status machine |
| `announcements.py` | Uzbek/Russian text, fact check, discrimination screen |
| `telegram.py` | TEST guard, mock/http transports, error codes |
| `workflow.py` | orchestration, publication retry rules, report |
| `store.py` | local JSON state (`state/`, git-ignored) |
| `server.py` | FastMCP stdio server |
| `fixtures/test_company.json` | synthetic Chilonzor test branch + ru labels |
| `tests/` | 22 offline tests + 1 real stdio test |
| `demo/scenario.py` | writes evidence files from a real run |
| `demo/render_evidence.py` | chat HTML for the screenshot |

## Run

```bash
# tests (uses the mars_lms venv)
mcp-servers/mars_lms/.venv/Scripts/python.exe -m unittest discover -s mcp-servers/mars_hr/tests -p "test_*.py" -v

# scenario + evidence
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/scenario.py
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/render_evidence.py
```

Hermes `config.yaml`:

```yaml
mcp_servers:
  mars_hr:
    command: ${MARS_MCP_PYTHON}
    args: ["${PYTHONPATH}/../mcp-servers/mars_hr/server.py"]
    enabled: true
```

## Rules

- Test data only. Production read, write and delete are forbidden.
- Salary and contacts are never generated.
- No Telegram id is invented; missing config means `CONFIG_MISSING`.
- A mock publication is always reported as mock, never as real.

Configuration blockers: `agents/c-level/07-hr/workflows/PENDING_CONFIGURATION.md`.
