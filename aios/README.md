# MARS AIOS New Group Pilot

This first pilot runs locally under a trusted human operator. It stores four
cards in a separate Hermes Kanban database for each tenant, branch and
workflow. CMO reviews demand. COO and HR use that result to review room and
staffing capacity. The CEO card depends on all three findings.

From the repository root:

```powershell
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample init
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample status
```

To exercise the board with synthetic outcomes, use the same scope for each command:

```powershell
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample record demand demand-supported
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample record rooms rooms-available
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample record staffing insufficient-evidence
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample record decision defer
runtime/venv/Scripts/python.exe aios/pilot.py --tenant fixture --branch demo --workflow sample lesson
```

Allowed outcomes are defined in `policy.py`. All three upstream results must
support a proposal before the CEO card can record `propose-group`. Repeating a
completed outcome returns the existing result. Reusing the same workflow scope
reuses the same card identities. Use a new workflow ID for a new review.

| Area | Pilot implementation | Before service rollout |
|---|---|---|
| Identity | Fixed profile assignment and a local operator trusted by OS access | Authenticated human and agent principals bound to execution IDs |
| RBAC | Fixed roles, action checks and declared per-step MCP allowlists | Bind allowlists to real MCP calls and deny direct worker bypass |
| ABAC | Scope and dependencies checked for cards and parent results | Derive tenant and branch from trusted identity and verify live resource access |
| State | Hermes Kanban cards, dependencies and outcomes | Add service deployment and operator controls |
| A2A | Operator records typed outcomes that downstream cards can receive | Run actual workers through a controlled dispatcher and verify run identity |
| Memory | Completed decisions can generate a fixed-vocabulary lesson proposal | Human reviews before publishing to Obsidian; compare changes with a fixed baseline |

Each board is stored under the ignored `runtime/aios-pilot/` directory. The
local entry point trusts anyone who can invoke it or edit its files. Separate
databases help organize scopes. A hosted AaaS deployment needs authenticated
access and isolation enforced outside this CLI. Keep the dev admin credentials
out of worker profiles, Kanban cards and memory. This pilot records feasibility
proposals only. Group creation remains a separate human action.

## Guarded LMS Reads

For an operator-managed live run, use the dedicated pilot worker from the
repository root. The service credential must belong to the requested branch.

```powershell
runtime/venv/Scripts/python.exe aios/live_worker.py --tenant mars --branch <LMS-branch-id> --workflow live-new-group-01
```

Supply `MARS_AIOS_SERVICE_TOKEN` through the operator's trusted environment.
For an authorized development check, pass `--dev-admin` to load the local
development account and verify its branch. The operator can omit `--branch`
in that mode. The worker claims the native card, starts the guarded MCP
process, verifies the result's task/run/branch binding, and records the outcome
against the same run. The current snapshots support evidence collection only.
The decision stays `defer` pending course, room-slot, and mentor availability data.
Completed steps are reused on retry. An unavailable read blocks its card for
operator review.

For model-driven execution, use a separate workflow ID:

```powershell
runtime/venv/Scripts/python.exe aios/live_worker.py --tenant mars-dev --workflow live-agent-new-group-01 --hermes-agent --dev-admin
```

This operator command launches CMO, then COO and HR concurrently, then CEO.
Hermes uses OpenRouter with `nvidia/nemotron-3-ultra-550b-a55b:free`. Each read worker
uses an isolated temporary home and can call only its designated guarded LMS
tool. The operator process verifies the receipt against the claim before
completing the card. The CEO turn receives only the verified aggregate handoffs.
Set `OPENROUTER_API_KEY` in the project root `.env` before dispatch. Managed
profiles read that key locally and keep it out of their profile configurations.
An isolated worker receives only the OpenRouter key. For a scoped service
account, omit `--dev-admin`, supply `MARS_AIOS_SERVICE_TOKEN` and pass `--branch`.
Use an operator-controlled machine. Isolation from users with access to the
same OS account or Kanban database requires a separate service boundary.

`guarded_mcp.py` exposes three parameterless MCP tools. Each call checks the
native Kanban task, current run, active claim, assignee, dependencies and
workflow scope in the pilot database. It checks the authenticated LMS branch
before fetching evidence. Only fixed GET routes can leave this transport.
Outputs contain aggregate metrics and omit raw records.

### Direction and slot evidence

To evaluate a particular slot, add all five selection arguments. Use the exact
direction label returned by LMS demand statistics and an Asia/Tashkent slot.
Replace the example date and direction with the planned values.

```powershell
runtime/venv/Scripts/python.exe aios/live_worker.py --tenant mars-dev --workflow live-agent-slot-01 --hermes-agent --dev-admin --direction "EXACT LMS LABEL" --slot-date YYYY-MM-DD --slot-start 18:00 --slot-end 20:00 --threshold 8
```

The selection is part of the Kanban board key, card body and guarded receipt.
Pass the same selection to `pilot.py status` or `pilot.py lesson` for that board.
CMO reads `GET /api/branch/demand-stats` with the selected threshold. Its count
represents total waiting demand for the direction. An absent direction is
reported as missing evidence. COO and HR read `GET /api/branch/workload-planning`.
The current response provides branch planning totals, so both report the lack of
verified availability for the selected slot. CEO records a `defer` with the
stage-specific gaps. The proposal rule requires supportive verified receipts
for all three stages with the same selection. Any future proposal is for human
review. This workflow issues no LMS group creation call.

The previous availability experiment is archived because its route is absent
from the deployed Swagger. `--verify-availability` is supported for inspecting
its historical cards with `status` or `review`. The live launcher and MCP
transport reject the experimental route.

See [the architecture](../docs/aios/Architecture.md), [guardrails](../rules/README.md)
and [decision tree](../rules/decision-tree.md) for the service boundary.

### Review in Hermes Dashboard

Run `aios/pilot.py` with the same tenant, canonical branch ID, workflow and
selection arguments, followed by `review`. It validates the completed cards,
dependencies, MCP receipts and CEO decision, then publishes a separate Kanban
snapshot and a `Lesson-Proposal.md` draft. The JSON response supplies the exact
`kanban_home` and `board` values. Repeating the command reuses an equivalent
snapshot. An incomplete workflow or conflicting snapshot is rejected.

From the repository root, launch the native dashboard in a fresh PowerShell
session and apply the environment values to that session only.

```powershell
$env:HERMES_KANBAN_HOME = 'KANBAN_HOME_FROM_REVIEW'
$env:HERMES_KANBAN_BOARD = 'BOARD_FROM_REVIEW'
.\hermes.bat dashboard --host 127.0.0.1 --port 9120 --no-open
```

Open the Kanban tab and select **AIOS review - WORKFLOW**. Inspect the CEO card's
run for the decision and gap codes. Dashboard edits affect the snapshot. Use
the original pilot commands to operate the source run. The lesson draft is
prepared for human review and does not publish memory or activate a policy.

Configure this server only in isolated pilot workers. Use absolute paths to the
MARS MCP virtual environment and this script. Forward the five Kanban variables
from the dispatcher and provide a branch-scoped service credential through the
trusted launch environment. The values below are variable references.

```yaml
mcp_servers:
  mars_pilot_guard:
    command: <absolute MCP environment Python path>
    args: [<absolute path to aios/guarded_mcp.py>]
    env:
      HERMES_PROFILE: '${HERMES_PROFILE}'
      HERMES_KANBAN_DB: '${HERMES_KANBAN_DB}'
      HERMES_KANBAN_TASK: '${HERMES_KANBAN_TASK}'
      HERMES_KANBAN_RUN_ID: '${HERMES_KANBAN_RUN_ID}'
      HERMES_KANBAN_CLAIM_LOCK: '${HERMES_KANBAN_CLAIM_LOCK}'
      MARS_AIOS_SERVICE_TOKEN: '${MARS_AIOS_SERVICE_TOKEN}'
```

Keep other LMS MCP servers, generic shell access and direct LMS network access
outside the worker boundary. The local claim check trusts the operating system
and the board database. An AaaS service needs a separate worker identity and
credential boundary. Keep the dev admin token in operator tests. Production
changes require a separate execution service with scoped credentials, server-side
validation and an explicit human approval bound to the requested operation.
