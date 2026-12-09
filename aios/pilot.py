"""Local operator entry point for a durable Hermes Kanban pilot."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from policy import POLICY_VERSION, STEPS, Principal, Scope, Selection, authorize

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "runtime/aios-pilot"


class Board:
    def __init__(self, directory):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)

    def command(self, *args):
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("HERMES_KANBAN_")}
        env.update(HERMES_HOME=str(self.directory), PYTHONPATH=str(ROOT / "hermes-agent"),
                   PYTHONIOENCODING="utf-8")
        return subprocess.check_output(
            [sys.executable, "-m", "hermes_cli.main", "kanban", *args],
            cwd=self.directory, env=env, encoding="utf-8",
        )

    def create(self, *, title, body, profile, tenant, key, parents):
        args = ["create", title, "--body", body, "--assignee", profile,
                "--tenant", tenant, "--idempotency-key", key, "--json"]
        for parent in parents:
            args.extend(["--parent", parent])
        return json.loads(self.command(*args))["id"]

    def show(self, card):
        return json.loads(self.command("show", card, "--json"))


def scope_key(scope):
    parts = [POLICY_VERSION, scope.tenant, scope.branch, scope.workflow, scope.purpose]
    if scope.selection:
        parts.append(scope.selection_spec())
    if scope.verify_availability:
        parts.append("slot-availability-v1")
    payload = json.dumps(parts)
    return hashlib.sha256(payload.encode()).hexdigest()


def card_spec(scope, name):
    step = STEPS[name]
    spec = {
        "policy_version": POLICY_VERSION, "tenant": scope.tenant, "branch": scope.branch,
        "workflow": scope.workflow, "purpose": scope.purpose, "step": name, "profile": step.profile,
    }
    if scope.selection:
        spec["selection"] = scope.selection_spec()
    if scope.verify_availability:
        spec["verify_availability"] = True
    return spec


def create_workflow(board, scope, operator):
    cards = {}
    board.command("init")
    for name, step in STEPS.items():
        authorize(operator, "submit", name, scope)
        cards[name] = board.create(
            title=f"MARS new-group pilot: {name}",
            body=json.dumps(card_spec(scope, name), sort_keys=True),
            profile=step.profile, tenant=scope.tenant,
            key=f"mars-pilot:{scope_key(scope)}:{name}",
            parents=[cards[parent] for parent in step.parents],
        )
    return cards


def checked_task(board, scope, name, cards):
    raw = board.show(cards[name])
    task = raw.get("task", raw)
    expected = card_spec(scope, name)
    if (task.get("assignee") != expected["profile"] or task.get("tenant") != scope.tenant
            or task.get("body") != json.dumps(expected, sort_keys=True)
            or set(raw.get("parents", [])) != {cards[parent] for parent in STEPS[name].parents}):
        raise PermissionError("Card is outside the configured workflow")
    return task


def record_result(board, scope, cards, operator, name, outcome):
    step = STEPS[name]
    principal = Principal(step.profile, step.role, scope)
    authorize(operator, "record", name, scope)
    if outcome not in step.outcomes:
        raise ValueError("Outcome is not allowed for this step")
    task = checked_task(board, scope, name, cards)
    if task["status"] == "done" and task.get("result") == outcome:
        return
    if task["status"] != "ready":
        raise ValueError("Only a ready operator pilot card accepts a result")
    evidence = {}
    for parent in step.parents:
        authorize(principal, "receive", name, scope, source=parent)
        upstream = checked_task(board, scope, parent, cards)
        if upstream["status"] != "done" or upstream.get("result") not in STEPS[parent].outcomes:
            raise ValueError("Required upstream result is missing")
        evidence[parent] = upstream["result"]
    if name == "decision" and outcome == "propose-group" and evidence != {
        "demand": "demand-supported", "rooms": "rooms-available", "staffing": "staffing-available",
    }:
        raise ValueError("Group proposal requires supportive evidence in all three steps")
    board.command("complete", cards[name], "--result", outcome, "--summary", outcome)
    task = checked_task(board, scope, name, cards)
    if task["status"] != "done" or task.get("result") != outcome:
        raise ValueError("Kanban did not persist the expected outcome")


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise argparse.ArgumentTypeError("Expected a short ID using letters, numbers, _ or -")
    return value


def add_selection_arguments(parser):
    parser.add_argument("--direction", help="Exact direction label from LMS demand statistics")
    parser.add_argument("--slot-date", help="Slot date in YYYY-MM-DD, Asia/Tashkent")
    parser.add_argument("--slot-start", help="Start time in HH:MM, Asia/Tashkent")
    parser.add_argument("--slot-end", help="End time in HH:MM, Asia/Tashkent")
    parser.add_argument("--threshold", type=int, help="Minimum waiting count for the direction")
    parser.add_argument("--verify-availability", action="store_true", help="Require matching dated backend confirmations")


def requested_selection(parser, args):
    values = (args.direction, args.slot_date, args.slot_start, args.slot_end, args.threshold)
    if all(value is None for value in values) and not args.verify_availability:
        return None
    if not all(value is not None for value in values) or not args.workflow.startswith("live-"):
        parser.error("Scoped evidence requires a live workflow and all five selection arguments")
    try:
        return Selection(*values)
    except ValueError as error:
        parser.error(str(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("tenant", "branch", "workflow"):
        parser.add_argument(f"--{field}", required=True, type=identifier)
    add_selection_arguments(parser)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("status")
    record = commands.add_parser("record")
    record.add_argument("step", choices=STEPS)
    record.add_argument("outcome")
    commands.add_parser("lesson")
    commands.add_parser("review", help="Publish the completed scoped pilot for dashboard review")
    args = parser.parse_args()
    if args.command == "record" and args.workflow.startswith("live-"):
        parser.error("Live workflow outcomes are recorded by the guarded worker")
    scope = Scope(args.tenant, args.branch, args.workflow, selection=requested_selection(parser, args),
                  verify_availability=args.verify_availability)
    directory = STATE / scope_key(scope)
    if args.command != "init" and not (directory / "kanban.db").is_file():
        parser.error("Initialize this pilot scope first")
    if args.command == "review":
        from review import publish_review

        print(json.dumps(publish_review(scope), indent=2))
        return
    board = Board(directory)
    operator = Principal("local-pilot-operator", "operator", scope)
    cards = create_workflow(board, scope, operator)
    if args.command == "record":
        record_result(board, scope, cards, operator, args.step, args.outcome)
    if args.command == "lesson":
        decision = checked_task(board, scope, "decision", cards)
        if decision["status"] != "done" or decision.get("result") not in STEPS["decision"].outcomes:
            parser.error("A completed decision is required")
        # A fixed-vocabulary proposal remains outside the Obsidian vault until review.
        proposal = directory / "Lesson-Proposal.md"
        contents = ("# New Group Pilot Lesson\n\n## Review Status\n\nProposed, awaiting human review.\n\n"
                    f"## Decision\n\nOutcome: {decision['result']}.\n\n"
                    "## Lesson\n\nRequire demand, room and staffing evidence before proposing a group.\n")
        if not proposal.exists():
            try:
                with proposal.open("x", encoding="utf-8") as file:
                    file.write(contents)
            except FileExistsError:
                pass
        print(proposal)
        return
    info = {}
    for name, card in cards.items():
        task = checked_task(board, scope, name, cards)
        info[name] = {"id": card, "status": task["status"], "result": task.get("result")}
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
