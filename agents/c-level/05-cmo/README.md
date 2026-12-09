# MARS CMO Agent (`mars-cmo`)

Human owner: Muhammadrizo (`@rizo_x7k`). Reports to CEO Rustam (`@rustam106`).

```text
CEO — Rustam (mars-ceo)
└── C-level: mars-cmo (Muhammadrizo)
    └── enrollment-analyst (sub-agent)
```

## Overview

`mars-cmo` inspects read-only MARS LMS signals via the shared `mars_lms` stdio MCP server:
- waiting-list and pending-approval queues (`get_pending_approvals`),
- recent incomplete onboarding/follow-up records (`new_student_followup`),
- branch student rosters and recorded payments (`list_students`, `get_payments`),
- bounded delegation to `enrollment-analyst` (`c_level_delegation_plan`).

Advertising spend, external ad-platform attribution, CAC/LTV, NPS surveys and full-cohort lead denominators are not supplied by `mars_lms` and must be reported as unavailable unless supplied by an authorized external report.

## Install, Sync and Check

From repository root (`Hermes-2` / `Rustam-hermesi`):

```powershell
.\runtime\venv\Scripts\python.exe agents/install.py cmo --sync
.\runtime\venv\Scripts\python.exe agents/install.py all --check
.\runtime\venv\Scripts\python.exe -m unittest agents.tests.test_install -v
```

## Run and Verify

```powershell
.\hermes-2.bat -p mars-cmo mcp test mars_lms
.\hermes-2.bat -p mars-cmo chat
```

Or launch the Web Dashboard and select the **mars-cmo** profile:

```powershell
.\hermes-2.bat dashboard --port 9119 --host 127.0.0.1 --skip-build --no-open
```

## Files

- `soul.md` — CMO persona, red lines and synthetic response standard
- `agents.md` — Operating contract, tool limits, KPI definitions and output format
- `api-contracts.md` — Verified `mars_lms` MCP tool-to-endpoint mapping and boundaries
- `sub-agents/01-enrollment-analyst/` — Child specialist contract and persona
- `evaluation-cases.json` / `evaluation.md` — 10 synthetic behavioral acceptance cases and test record
