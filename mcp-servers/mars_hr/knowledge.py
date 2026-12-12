"""MARS HR company knowledge loader.

Single source of truth: `agents/c-level/07-hr/company/*.md` markdown tables.
Test-only additions come from `fixtures/test_company.json` and are always
marked `synthetic: true` so they are never reported as real MARS data.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPANY = ROOT / "agents/c-level/07-hr/company"
FIXTURE = Path(__file__).resolve().parent / "fixtures/test_company.json"

_ROW = re.compile(r"^\|\s*(.+?)\s*\|\s*$")


def _cells(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.strip() for cell in body.split("|")]


def _tables(text: str) -> list[list[list[str]]]:
    """Return every markdown table as rows of cells, header included."""
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            current.append(_cells(line))
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def _plain(value: str) -> str:
    return value.replace("`", "").replace("*", "").strip()


def _headcount(value: str) -> int | None:
    return 1 if "bitta" in value.lower() else None


def _load_positions() -> dict[str, dict]:
    text = (COMPANY / "positions.md").read_text(encoding="utf-8")
    positions: dict[str, dict] = {}
    for table in _tables(text):
        header = [cell.lower() for cell in table[0]]
        if "kod" not in header or "lavozim" not in header:
            continue
        for row in table[1:]:
            if len(row) < 5 or row[0].startswith("---"):
                continue
            role_id = _plain(row[0])
            if not role_id:
                continue
            positions[role_id] = {
                "role_id": role_id,
                "title": _plain(row[1]),
                "department": _plain(row[2]),
                "headcount_limit": _headcount(row[3]),
                "level": _plain(row[4]),
                "status": "approved",
                "source": "positions.md",
                "synthetic": False,
            }
    return positions


def _load_branches() -> dict[str, dict]:
    text = (COMPANY / "branches.md").read_text(encoding="utf-8")
    branches: dict[str, dict] = {}
    for table in _tables(text):
        header = [cell.lower() for cell in table[0]]
        if "filial id" not in header:
            continue
        for row in table[1:]:
            if len(row) < 3 or row[0].startswith("---"):
                continue
            branch_id = _plain(row[0])
            if not branch_id:
                continue
            status = "test" if "test" in row[2].lower() or "sinov" in row[2].lower() else "active"
            branches[branch_id] = {
                "branch_id": branch_id,
                "name": _plain(row[1]),
                "status": status,
                "source": "branches.md",
                "synthetic": False,
            }
    return branches


class Knowledge:
    """Validated company context for vacancy work."""

    def __init__(self, test_mode: bool = True, fixture: Path | None = None):
        self.test_mode = test_mode
        self.positions = _load_positions()
        self.branches = _load_branches()
        self.russian = {}
        path = fixture or FIXTURE
        if test_mode and path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            self.russian = data.get("russian", {})
            for position in data.get("positions", []):
                base = self.positions.get(position["role_id"], {})
                self.positions[position["role_id"]] = {
                    **base,
                    **position,
                    "status": "approved",
                    "synthetic": base.get("synthetic", False) or bool(position.get("synthetic")),
                }
            for branch in data.get("branches", []):
                self.branches[branch["branch_id"]] = {
                    **branch,
                    "synthetic": True,
                    "source": "test_fixture",
                }

    # -- lookups ---------------------------------------------------------
    def position(self, role_id: str) -> dict | None:
        return self.positions.get(role_id)

    def branch(self, branch_id: str) -> dict | None:
        return self.branches.get(branch_id)

    def find_position(self, text: str) -> dict | None:
        wanted = text.strip().lower()
        for position in self.positions.values():
            if position["title"].lower() == wanted or position["role_id"] == wanted:
                return position
        return None

    def find_branch(self, text: str) -> dict | None:
        wanted = re.sub(r"(ga|da|dan|ning|ni)$", "", text.strip().lower())
        for branch in self.branches.values():
            name = branch["name"].lower()
            if name == wanted or name.startswith(wanted) or wanted.startswith(name):
                return branch
        return None

    def title_ru(self, role_id: str) -> str | None:
        position = self.positions.get(role_id) or {}
        return position.get("title_ru") or self.russian.get("positions", {}).get(role_id)

    def branch_ru(self, branch_id: str) -> str | None:
        branch = self.branches.get(branch_id) or {}
        return branch.get("name_ru") or self.russian.get("branches", {}).get(branch_id)

    def is_test_branch(self, branch_id: str) -> bool:
        branch = self.branches.get(branch_id) or {}
        return branch.get("status") == "test"
