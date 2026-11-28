"""Publish completed, verified pilot evidence for local Hermes Kanban review."""

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from hermes_worker import verify_receipt
from pilot import STATE, card_spec, scope_key
from policy import STEPS, decision

REVIEW_HOME = STATE / "review-dashboard"


def verified_workflow(db, scope):
    db.row_factory = sqlite3.Row
    tasks = db.execute("SELECT id, body, assignee, status, result, tenant, idempotency_key FROM tasks").fetchall()
    prefix = f"mars-pilot:{scope_key(scope)}:"
    by_key = {task["idempotency_key"]: task for task in tasks}
    if len(tasks) != len(STEPS) or set(by_key) != {prefix + step for step in STEPS}:
        raise ValueError("Expected only the four scoped pilot cards")

    proofs = {}
    task_ids = {}
    for name, step in STEPS.items():
        task = by_key[prefix + name]
        task_ids[name] = task["id"]
        parent_ids = {row["parent_id"] for row in db.execute(
            "SELECT parent_id FROM task_links WHERE child_id = ?", (task["id"],))}
        if (task["status"] != "done" or task["assignee"] != step.profile or task["tenant"] != scope.tenant
                or task["body"] != json.dumps(card_spec(scope, name), sort_keys=True)
                or parent_ids != {task_ids[parent] for parent in step.parents}):
            raise ValueError(f"Unexpected card state or scope for {name}")
        run = db.execute(
            """SELECT id, profile, status, outcome, started_at, ended_at, metadata FROM task_runs
               WHERE task_id = ? ORDER BY id DESC LIMIT 1""", (task["id"],)).fetchone()
        if (run is None or run["profile"] != step.profile or run["status"] != "done"
                or run["outcome"] != "completed" or run["ended_at"] is None):
            raise ValueError(f"Completed worker run required for {name}")
        receipt = json.loads(run["metadata"] or "{}")
        if (not isinstance(receipt, dict) or receipt.get("mode") not in {"hermes-agent", "guarded-stdio"}
                or receipt.get("task_id") != task["id"] or receipt.get("run_id") != run["id"]
                or receipt.get("branch_id") != scope.branch or receipt.get("selection") != scope.selection_spec()):
            raise ValueError(f"Invalid worker receipt for {name}")
        if step.tools:
            if receipt.get("mcp_read_verified") is not True:
                raise ValueError(f"Verified MCP read required for {name}")
            proof = verify_receipt(receipt, task["id"], run["id"], name, scope)
            outcome = proof["assessment"]
        else:
            when = receipt.get("evaluated_at")
            if scope.verify_availability and (type(when) not in {int, float}
                                              or not run["started_at"] <= when < run["ended_at"] + 1):
                raise ValueError("Stored decision time is outside the worker run")
            outcome, proof = decision(scope, proofs, evaluated_at=when)
            if receipt.get("gaps") != proof["gaps"]:
                raise ValueError("Stored decision gaps disagree with verified evidence")
        if task["result"] != outcome:
            raise ValueError(f"Stored outcome disagrees with evidence for {name}")
        proofs[name] = proof
    return task_ids, proofs, outcome


def draft_lesson(scope, task_ids, proofs, outcome):
    slot = scope.selection
    gaps = proofs["decision"]["gaps"]
    lines = [
        "# New Group Pilot Lesson", "", "## Review Status", "", "Proposed, awaiting human review.",
        "", "## Evidence", "",
        f"- Workflow: {scope.workflow}",
        f"- Requested slot: {slot.date} {slot.start}–{slot.end} (Asia/Tashkent)",
        f"- Decision: {outcome} ({task_ids['decision']})",
    ]
    for step in ("demand", "rooms", "staffing"):
        proof = proofs[step]
        lines.append(f"- {step} ({task_ids[step]}): {proof['assessment']}; "
                     f"{proof['source']}; {proof['coverage']}.")
        if step in gaps:
            lines.append(f"  - Gap: {gaps[step]}")
    lines.extend([
        "", "## Proposed Check", "",
        "Use the selected direction and threshold for demand. Before proposing a group, require "
        "independent room and qualified mentor availability for the same dated slot.", "",
        "## Acceptance Evidence", "",
        "Replay the workflow with dated resource evidence and with either resource missing. "
        "Check that only the fully supported case can produce a proposal for human review.", "",
    ])
    return "\n".join(lines)


def publish_review(scope):
    if scope.selection is None or not scope.workflow.startswith("live-"):
        raise ValueError("Review requires a scoped live workflow")
    slug = scope_key(scope)
    source = STATE / slug / "kanban.db"
    boards = REVIEW_HOME / "kanban" / "boards"
    boards.mkdir(parents=True, exist_ok=True)
    target = boards / slug
    with tempfile.TemporaryDirectory(dir=REVIEW_HOME) as scratch:
        staging = Path(scratch) / slug
        staging.mkdir()
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original, closing(
                sqlite3.connect(staging / "kanban.db")) as snapshot:
            original.backup(snapshot)
            task_ids, proofs, outcome = verified_workflow(snapshot, scope)
        lesson = draft_lesson(scope, task_ids, proofs, outcome)
        (staging / "Lesson-Proposal.md").write_text(lesson, encoding="utf-8")
        (staging / "board.json").write_text(json.dumps({
            "slug": slug, "name": f"AIOS review - {scope.workflow}",
            "description": "Completed local pilot snapshot for human review.",
        }), encoding="utf-8")
        try:
            staging.rename(target)
        except OSError:
            if not target.is_dir():
                raise
            existing = target / "kanban.db"
            with closing(sqlite3.connect(existing.as_uri() + "?mode=ro", uri=True)) as db:
                if verified_workflow(db, scope) != (task_ids, proofs, outcome):
                    raise ValueError("An existing review board contains different evidence")
            if (target / "Lesson-Proposal.md").read_text(encoding="utf-8") != lesson:
                raise ValueError("An existing review board contains a different lesson")
    return {"board": slug, "kanban_home": str(REVIEW_HOME),
            "lesson": str(target / "Lesson-Proposal.md"), "decision": outcome}
