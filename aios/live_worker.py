"""Run the new-group Kanban pilot through guarded MCP stdio."""

import argparse
import asyncio
import json
import os
import secrets
import sys
from contextlib import closing
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from pilot import (ROOT, STATE, Board, add_selection_arguments, checked_task, create_workflow,
                   identifier, requested_selection, scope_key)
from policy import STEPS, Principal, Scope, authorize, decision

sys.path.insert(0, str(ROOT / "hermes-agent"))
from hermes_cli import kanban_db
from hermes_cli.kanban_db_connect import connect


async def dev_identity():
    """Operator-only live verification using the previously authorized dev account."""
    import httpx
    from dotenv import dotenv_values

    config = dotenv_values(ROOT / ".env")
    identity = config.get("MARS_PHONE") or config.get("MARS_EMAIL")
    password = config.get("MARS_PASSWORD")
    if not identity or not password:
        raise ValueError("MARS development credentials are unavailable")
    base = "https://mars-backend-six.vercel.app"
    async with httpx.AsyncClient(timeout=20, trust_env=False, follow_redirects=False) as client:
        login = await client.post(base + "/api/auth/login", json={
            "identifier": identity, "email" if "@" in identity else "phone": identity,
            "password": password, "role": "admin",
        })
        if login.status_code != 200:
            raise ValueError(f"Development login refused (HTTP {login.status_code})")
        body = login.json()
        token = body.get("token") or body.get("accessToken")
        if not isinstance(token, str) or not token:
            raise ValueError("Development login did not provide an access token")
        result = await client.get(base + "/api/branch/me", headers={"Authorization": f"Bearer {token}"})
        if result.status_code != 200:
            raise ValueError(f"Branch identity refused (HTTP {result.status_code})")
        branch = result.json().get("branch", {})
        return token, branch.get("_id") or branch.get("id")


async def evidence_for(task, step, scope, db_path, token):
    from hermes_worker import verify_receipt

    executable = ROOT / "mcp-servers/mars_lms/.venv" / (
        "Scripts/python.exe" if os.name == "nt" else "bin/python"
    )
    params = StdioServerParameters(command=str(executable), args=[str(ROOT / "aios/guarded_mcp.py")], env={
        "HERMES_KANBAN_DB": str(db_path), "HERMES_KANBAN_TASK": task.id,
        "HERMES_KANBAN_RUN_ID": str(task.current_run_id), "HERMES_KANBAN_CLAIM_LOCK": task.claim_lock,
        "HERMES_PROFILE": task.assignee, "MARS_AIOS_SERVICE_TOKEN": token,
    })
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            result = await session.call_tool(STEPS[step].tools[0], {})
    # Support both SDK field naming conventions and FastMCP text-only dict results.
    data = getattr(result, "structured_content", getattr(result, "structuredContent", None))
    failed = getattr(result, "is_error", getattr(result, "isError", True))
    if not failed and data is None and len(result.content) == 1:
        block = result.content[0]
        if getattr(block, "type", None) == "text":
            try:
                data = json.loads(block.text)
            except json.JSONDecodeError:
                pass
    if failed or not isinstance(data, dict):
        raise ValueError("Guard denied the read or returned an invalid evidence binding")
    return verify_receipt(data, task.id, task.current_run_id, step, scope)


def validate_profiles():
    registry = json.loads((ROOT / "agents/c-level/registry.json").read_text(encoding="utf-8"))
    known = {entry["id"]: entry for entry in registry["roles"]}
    for step in STEPS.values():
        role = known.get(step.profile)
        if role is None:
            raise ValueError(f"Unknown pilot profile {step.profile}")
        if not all((ROOT / "agents/c-level" / role["folder"] / name).is_file()
                   for name in ("agents.md", "soul.md")):
            raise ValueError(f"Incomplete pilot profile {step.profile}")


async def run(scope, token, *, inference=None):
    from hermes_worker import hermes_turn, verify_receipt

    if scope.verify_availability:
        raise PermissionError("The availability experiment is archived; use the deployed LMS routes")
    validate_profiles()
    board = Board(STATE / scope_key(scope))
    operator = Principal("local-pilot-operator", "operator", scope)
    cards = create_workflow(board, scope, operator)
    db_path = board.directory / "kanban.db"
    with closing(connect(db_path)) as db:
        async def run_step(name):
            step = STEPS[name]
            current = checked_task(board, scope, name, cards)
            if current["status"] == "done":
                completed_proof(name)
                print(json.dumps({"step": name, "task": cards[name], "status": "already-done"}), flush=True)
                return
            if current["status"] != "ready":
                raise ValueError(f"Step {name} is {current['status']}; inspect the board before retrying")
            task = kanban_db.claim_task(db, cards[name], ttl_seconds=120, claimer=secrets.token_urlsafe(32))
            if task is None:
                raise ValueError(f"Could not claim step {name}")
            try:
                principal = Principal(task.assignee, step.role, scope)
                parents = {}
                for parent in step.parents:
                    authorize(principal, "receive", name, scope, source=parent)
                    upstream = checked_task(board, scope, parent, cards)
                    parents[parent] = completed_proof(parent)
                    if (upstream["status"] != "done"
                            or upstream.get("result") != parents[parent].get("assessment", "insufficient-evidence")):
                        raise ValueError("Upstream outcome does not match its receipt")
                if inference:
                    outcome, proof = await hermes_turn(task, name, scope, db_path, token, parents, inference)
                elif step.tools:
                    authorize(principal, "read_mcp", name, scope, tool=step.tools[0])
                    proof = await asyncio.wait_for(evidence_for(task, name, scope, db_path, token), timeout=80)
                    outcome = proof.get("assessment", "insufficient-evidence")
                else:
                    outcome, proof = decision(scope, parents)
                if not inference:
                    proof.update(mode="guarded-stdio", task_id=task.id, run_id=task.current_run_id,
                                 branch_id=scope.branch)
                if not kanban_db.complete_task(db, task.id, result=outcome, summary=outcome, metadata=proof,
                                                expected_run_id=task.current_run_id, fire_lifecycle_hook=False):
                    raise ValueError("Kanban run changed before completion")
                print(json.dumps({"step": name, "profile": task.assignee, "task": task.id,
                                  "run": task.current_run_id, "outcome": outcome, **proof}), flush=True)
            except BaseException as error:
                kanban_db.block_task(db, task.id, reason="Guarded pilot evidence unavailable",
                                     kind="capability", expected_run_id=task.current_run_id)
                print(json.dumps({"step": name, "task": task.id, "status": "blocked",
                                  "reason": str(error) if isinstance(error, ValueError) else type(error).__name__}),
                      flush=True)
                raise

        def completed_proof(name):
            runs = kanban_db.list_runs(db, cards[name], include_active=False)
            if not runs:
                raise ValueError("Completed stage has no run receipt")
            run = runs[-1]
            proof = run.metadata or {}
            if inference or scope.selection:
                mode = "hermes-agent" if inference else "guarded-stdio"
                if (run.profile != STEPS[name].profile or proof.get("mode") != mode
                        or proof.get("task_id") != cards[name] or proof.get("run_id") != run.id
                        or proof.get("branch_id") != scope.branch or proof.get("selection") != scope.selection_spec()
                        or (STEPS[name].tools and proof.get("mcp_read_verified") is not True)):
                    raise ValueError("Completed card lacks the expected worker receipt")
                if scope.selection and STEPS[name].tools:
                    return verify_receipt(proof, cards[name], run.id, name, scope)
            return {key: proof[key] for key in ("source", "coverage", "metrics", "gaps") if key in proof}

        await run_step("demand")
        parallel = await asyncio.gather(run_step("rooms"), run_step("staffing"), return_exceptions=True)
        if any(isinstance(result, BaseException) for result in parallel):
            raise ValueError("Room or staffing stage blocked; inspect the board")
        await run_step("decision")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True, type=identifier)
    parser.add_argument("--workflow", required=True, type=identifier)
    parser.add_argument("--branch", type=identifier)
    parser.add_argument("--dev-admin", action="store_true", help="Use the local development account for read verification")
    parser.add_argument("--hermes-agent", action="store_true", help="Run isolated Hermes model turns for the claimed cards")
    add_selection_arguments(parser)
    args = parser.parse_args()
    if not args.workflow.startswith("live-"):
        parser.error("Live workflow IDs must start with live-")
    if args.workflow.startswith("live-agent-") != args.hermes_agent:
        parser.error("Use live-agent-* IDs only with --hermes-agent")
    if args.verify_availability:
        parser.error("The availability experiment is archived; use the deployed LMS routes")
    selection = requested_selection(parser, args)
    inference = None
    if args.hermes_agent:
        from hermes_worker import current_inference
        inference = current_inference()
    if args.dev_admin:
        token, observed = await dev_identity()
        if args.branch is not None and args.branch != observed:
            parser.error("Development account belongs to another branch")
        branch = observed
    else:
        token, branch = os.environ.get("MARS_AIOS_SERVICE_TOKEN"), args.branch
    if not token or not branch or len(branch) != 24 or any(char not in "0123456789abcdef" for char in branch):
        parser.error("A service token and canonical branch ID are required")
    await run(Scope(args.tenant, branch, args.workflow, selection=selection,
                    verify_availability=args.verify_availability), token, inference=inference)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ValueError as error:
        raise SystemExit(str(error)) from None
    except (Exception, KeyboardInterrupt) as error:
        raise SystemExit(f"Guarded pilot unavailable ({type(error).__name__}); inspect the Kanban card status") from None
