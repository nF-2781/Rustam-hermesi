"""Claim-bound, read-only MCP surface for the local AIOS pilot."""

import hashlib
import argparse
import hmac
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from types import MappingProxyType

import httpx
from mcp.server.fastmcp import FastMCP

from pilot import STATE, card_spec, scope_key
from policy import STEPS, Principal, Scope, Selection, assess_scoped, authorize

BASE_URL = "https://mars-backend-six.vercel.app"
BRANCH_CONTEXT = "/api/branch/me"
DEMAND_STATS = "/api/branch/demand-stats"
ROUTES = MappingProxyType({
    "pilot_demand_snapshot": ("/api/branch/waitlist", {"status": "waiting", "limit": 25}),
    "pilot_room_capacity": ("/api/branch/workload-planning", {}),
    "pilot_mentor_capacity": ("/api/branch/workload-planning", {}),
})
MAX_BODY = 2 * 1024 * 1024
SERVER = FastMCP("mars-aios-guard")
_receipt_path = None


def bound_run(environment):
    """Resolve authority from the outstanding Kanban claim, never tool arguments."""
    try:
        board = Path(environment["HERMES_KANBAN_DB"]).resolve(strict=True)
        task_id = environment["HERMES_KANBAN_TASK"]
        run_id = int(environment["HERMES_KANBAN_RUN_ID"])
        lock = environment["HERMES_KANBAN_CLAIM_LOCK"]
        profile = environment["HERMES_PROFILE"]
    except (KeyError, OSError, ValueError):
        raise PermissionError("Missing Kanban run binding") from None
    if (board.name != "kanban.db" or board.parent.parent != STATE.resolve()
            or not lock or not re.fullmatch(r"t_[0-9a-f]+", task_id)):
        raise PermissionError("Kanban board or claim is outside this pilot")
    with closing(sqlite3.connect(board.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("""
            SELECT t.body, t.tenant, t.assignee, t.idempotency_key,
                   t.status, t.claim_lock, t.claim_expires,
                   r.profile, r.status AS run_status, r.claim_lock AS run_lock, r.ended_at
              FROM tasks t JOIN task_runs r ON r.task_id=t.id AND r.id=t.current_run_id
             WHERE t.id=? AND r.id=?
            """, (task_id, run_id)).fetchone()
        if (row is None or row["status"] != "running" or row["run_status"] != "running"
                or row["ended_at"] is not None or not row["claim_expires"]
                or row["claim_expires"] <= time.time()
                or profile != row["assignee"] or profile != row["profile"]
                or not hmac.compare_digest(lock, row["claim_lock"] or "")
                or not hmac.compare_digest(lock, row["run_lock"] or "")):
            raise PermissionError("Kanban claim is invalid, expired or reassigned")
        parents = db.execute("""
            SELECT p.status, p.idempotency_key FROM task_links l
              JOIN tasks p ON p.id=l.parent_id WHERE l.child_id=?
            """, (task_id,)).fetchall()
    try:
        body = json.loads(row["body"])
        selection = Selection(**body["selection"]) if "selection" in body else None
        verification = body.get("verify_availability", False)
        if verification is not False:
            raise PermissionError("Availability experiment is archived and has no live tool access")
        scope = Scope(body["tenant"], body["branch"], body["workflow"], selection=selection)
        name = body["step"]
        step = STEPS[name]
        expected = card_spec(scope, name)
    except (KeyError, TypeError, ValueError):
        raise PermissionError("Malformed pilot card") from None
    if not re.fullmatch(r"[0-9a-f]{24}", scope.branch):
        raise PermissionError("Pilot card requires a canonical LMS branch ID")
    prefix = f"mars-pilot:{scope_key(scope)}:"
    if (body != expected or scope.tenant != row["tenant"] or profile != step.profile
            or board.parent.name != scope_key(scope) or row["idempotency_key"] != prefix + name
            or {parent["idempotency_key"] for parent in parents} != {
                prefix + parent for parent in step.parents}
            or any(parent["status"] != "done" for parent in parents)):
        raise PermissionError("Pilot card scope or dependency mismatch")
    return Principal(profile, step.role, scope), name, task_id, run_id


class ReadTransport:
    """Only the fixed LMS origin and explicitly allowed GET resources."""

    def __init__(self, client):
        self.client = client

    async def read(self, path, params=None):
        query = {} if params is None else params
        if not isinstance(query, dict):
            raise PermissionError("LMS query denied")
        if path == DEMAND_STATS:
            threshold = query.get("threshold")
            permitted = set(query) == {"threshold"} and type(threshold) is int and 1 <= threshold <= 1000
        else:
            permitted = ((path == BRANCH_CONTEXT and not query)
                         or any(path == route and query == fixed for route, fixed in ROUTES.values()))
        if not permitted:
            raise PermissionError("LMS route or query denied")
        async with self.client.stream("GET", BASE_URL + path, params=params,
                                      follow_redirects=False) as response:
            if response.status_code != 200:
                raise PermissionError(f"LMS read refused (HTTP {response.status_code})")
            content = bytearray()
            async for block in response.aiter_bytes():
                if len(content) + len(block) > MAX_BODY:
                    raise ValueError("LMS response exceeds size limit")
                content.extend(block)
        result = json.loads(content)
        if not isinstance(result, dict) or result.get("success") is False:
            raise ValueError("Unexpected LMS response")
        return result


def project_result(tool, response):
    if tool == "pilot_demand_snapshot":
        records = response.get("items")
        if not isinstance(records, list):
            raise ValueError("Waitlist response has no record list")
        # The visible page does not establish total demand.
        return {"returned_waiting_records": len(records), "coverage": "response_page_only"}
    planning = response.get("planning")
    if not isinstance(planning, dict) or not isinstance(planning.get("overview"), dict):
        raise ValueError("Workload response has no planning overview")
    keys = ("totalRooms", "currentActiveGroupsCount") if tool == "pilot_room_capacity" else (
        "totalMentors", "currentActiveGroupsCount")
    overview = planning["overview"]
    metrics = {key: overview[key] for key in keys if type(overview.get(key)) is int and overview[key] >= 0}
    if not metrics:
        raise ValueError("Workload response has no supported aggregate metrics")
    return {"metrics": metrics, "coverage": "branch_summary_only"}


def scoped_result(step, tool, response, scope):
    selection = scope.selection
    if step == "demand":
        stats = response.get("stats")
        if (not isinstance(stats, dict) or type(stats.get("threshold")) is not int
                or stats["threshold"] != selection.threshold
                or not isinstance(stats.get("directions"), list)):
            raise ValueError("Unexpected demand statistics contract")
        matches = [row for row in stats["directions"]
                   if isinstance(row, dict) and row.get("direction") == selection.direction]
        metrics = {}
        if matches:
            count = matches[0].get("count")
            if len(matches) != 1 or type(count) is not int or count < 0:
                raise ValueError("Ambiguous direction count in demand statistics")
            metrics["direction_waiting_count"] = count
        output = {"metrics": metrics, "coverage": "direction_total_only"}
    else:
        output = project_result(tool, response)
    assessment, reason = assess_scoped(step, selection, output["metrics"])
    return {**output, "selection": scope.selection_spec(), "assessment": assessment, "reason": reason}


async def read_for_claim(tool, transport, environment):
    binding = bound_run(environment)
    principal, step, task_id, run_id = binding
    authorize(principal, "read_mcp", step, principal.scope, tool=tool)
    endpoint, params = ROUTES[tool]
    if step == "demand" and principal.scope.selection:
        endpoint, params = DEMAND_STATS, {"threshold": principal.scope.selection.threshold}
    identity = await transport.read(BRANCH_CONTEXT)
    branch = identity.get("branch")
    if not isinstance(branch, dict) or (branch.get("_id") or branch.get("id")) != principal.scope.branch:
        raise PermissionError("Authenticated LMS account belongs to a different branch")
    # Recheck the claim before the scoped request and before returning evidence.
    if bound_run(environment) != binding:
        raise PermissionError("Kanban claim changed")
    response = await transport.read(endpoint, params)
    output = (scoped_result(step, tool, response, principal.scope) if principal.scope.selection
              else project_result(tool, response))
    if bound_run(environment) != binding:
        raise PermissionError("Kanban claim changed")
    return {"task_id": task_id, "run_id": run_id, "branch_id": principal.scope.branch,
            "source": endpoint, **output}


async def read_tool(tool):
    token = os.environ.get("MARS_AIOS_SERVICE_TOKEN")
    if not token:
        raise PermissionError("Pilot service credential is unavailable")
    try:
        async with httpx.AsyncClient(headers={"Authorization": f"Bearer {token}",
                                             "Accept": "application/json"},
                                     trust_env=False, timeout=15) as client:
            result = await read_for_claim(tool, ReadTransport(client), os.environ)
        if _receipt_path is not None:
            # The trusted launcher places this file outside the model's workspace.
            # Only the first successful call is needed as evidence.
            try:
                with _receipt_path.open("x", encoding="utf-8") as receipt:
                    json.dump(result, receipt)
            except FileExistsError:
                pass
        return result
    except (httpx.HTTPError, sqlite3.Error, ValueError):
        # Do not let backend bodies, request headers or database paths enter tool errors.
        raise RuntimeError("Pilot read failed or its source data could not be verified") from None


@SERVER.tool()
async def pilot_demand_snapshot() -> dict:
    """Read direction statistics for scoped claims, or a waitlist count for legacy claims."""
    return await read_tool("pilot_demand_snapshot")


@SERVER.tool()
async def pilot_room_capacity() -> dict:
    """Read aggregate room metrics for the active rooms claim."""
    return await read_tool("pilot_room_capacity")


@SERVER.tool()
async def pilot_mentor_capacity() -> dict:
    """Read aggregate staffing metrics for the active staffing claim."""
    return await read_tool("pilot_mentor_capacity")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--binding-file", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if bool(args.binding_file) != bool(args.receipt):
        parser.error("An isolated binding and receipt must be configured together")
    if args.binding_file:
        # Only the MCP child receives the service token.
        binding = json.loads(args.binding_file.read_text(encoding="utf-8"))
        for key in ("HERMES_KANBAN_DB", "HERMES_KANBAN_TASK", "HERMES_KANBAN_RUN_ID",
                    "HERMES_KANBAN_CLAIM_LOCK", "HERMES_PROFILE", "MARS_AIOS_SERVICE_TOKEN"):
            os.environ[key] = binding[key]
        args.binding_file.unlink()
        _receipt_path = args.receipt
    SERVER.run(transport="stdio")
