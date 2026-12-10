"""`mcp-mars-audit` (`audit_tools.py`) tool testlari — tarmoqsiz (httpx.MockTransport).

Ishga tushirish:
    ./mcp-servers/mars_lms/.venv/Scripts/python.exe -m pytest mcp-servers/mars_lms/tests/test_audit_tools.py -q
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

_HERE = Path(__file__).resolve().parent
_TOOLS_PATH = _HERE.parent / "audit_tools.py"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


tools = _load("mars_audit_tools", _TOOLS_PATH)

AUDIT_LOGS = [
    {"_id": "l1", "userId": "u1", "createdAt": "2026-12-05T10:00:00Z", "action": "update", "entity": "student"},
    {"_id": "l2", "userId": "u2", "createdAt": "2026-12-05T11:00:00Z", "action": "update", "entity": "group"},
    {"_id": "l3", "userId": "u1", "createdAt": "2026-12-20T09:00:00Z", "action": "delete", "entity": "payment"},
    {"_id": "l4", "userId": "u1", "action": "no-date"},
]


class MockBackend:
    """Audit, identity va xodim endpointlarini taqlid qiladi."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.role = "admin"
        self.user_id = "u-admin"
        self.branch = "b1"
        self.patch_applies = True
        self.staff: dict[str, dict] = {
            "m1": {"_id": "m1", "role": "mentor", "isActive": True, "branch": "b1"},
            "m2": {"_id": "m2", "role": "mentor", "isActive": False, "branch": "b1"},
            "a1": {"_id": "a1", "role": "auditor", "isActive": True, "branch": "b1"},
            "s1": {"_id": "s1", "role": "mentor", "isActive": True, "branch": "b2"},
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body: dict = {}
        if request.content:
            try:
                body = json.loads(request.content)
            except ValueError:
                body = {}
        self.calls.append((request.method, path, body))

        if path == "/api/auth/login":
            return httpx.Response(200, json={"accessToken": "tok", "role": self.role})
        if path == "/api/auth/me":
            return httpx.Response(
                200,
                json={"user": {"_id": self.user_id, "role": self.role, "branch": {"_id": self.branch}}},
            )
        if path == "/api/branch/audit-logs":
            return httpx.Response(200, json={"logs": AUDIT_LOGS, "pagination": {"total": 4}})
        if path == "/api/branch/staff-accounts":
            return httpx.Response(200, json={"staff": list(self.staff.values())})
        if path.startswith("/api/branch/staff-accounts/"):
            parts = path.rstrip("/").split("/")
            member_id = parts[-1]
            if member_id not in self.staff:
                return httpx.Response(404, json={"message": "not found"})
            if request.method == "PATCH" and self.patch_applies:
                self.staff[member_id]["isActive"] = body.get("isActive", self.staff[member_id]["isActive"])
            return httpx.Response(200, json={"staff": self.staff[member_id]})
        if path == "/api/branch/students/s1":
            return httpx.Response(200, json={"student": {"_id": "s1", "branch": {"_id": "b1"}}})
        if path == "/api/branch/students/s2":
            return httpx.Response(200, json={"student": {"_id": "s2", "branch": {"_id": "b2"}}})
        if path == "/api/branch/students/nope":
            return httpx.Response(404, json={"message": "student not found"})
        return httpx.Response(200, json={"ok": True, "path": path})

    def patched(self) -> list[dict]:
        return [body for method, path, body in self.calls if method == "PATCH"]


@pytest.fixture()
def backend(monkeypatch, tmp_path):
    fake = MockBackend()
    client = tools.LMSClient(
        base_url="https://mock.local",
        phone="998900000000",
        password="x",
        transport=httpx.MockTransport(fake.handler),
    )
    client.token = "tok"
    client.authenticated_role = "admin"
    client.branch = {"_id": "b1", "name": "Chilonzor"}
    client.user = {"branch": "b1"}
    monkeypatch.setattr(tools, "CLIENT", client)
    monkeypatch.setattr(tools, "AUDIT_LOG_PATH", tmp_path / "audit.jsonl")
    return fake


# --- Ro'yxatga olish ---------------------------------------------------------


def test_mcp_registers_all_tools():
    names = {tool.name for tool in asyncio.run(tools.mcp.list_tools())}
    assert {"audit_read", "permission_check", "block_user"} <= names


# --- audit_read --------------------------------------------------------------


def test_audit_read_filters_by_user_and_date(backend):
    result = tools.audit_read(user_id="u1", from_date="2026-12-01", to_date="2026-12-11")
    assert result["status_code"] == 200
    assert result["success"] is True
    assert [row["_id"] for row in result["data"]] == ["l1"]
    assert result["details"]["meta"]["undated_excluded"] == 1
    assert result["details"]["filters"]["applied"] == "local"


def test_audit_read_paginates_locally(backend):
    result = tools.audit_read(limit=2, offset=2)
    assert [row["_id"] for row in result["data"]] == ["l3", "l4"]
    assert result["details"]["pagination"]["has_more"] is False


def test_audit_read_rejects_bad_date(backend):
    result = tools.audit_read(from_date="11-12-2026")
    assert result["status_code"] == 400
    assert backend.calls == []


def test_audit_read_rejects_reversed_range(backend):
    result = tools.audit_read(from_date="2026-12-11", to_date="2026-12-01")
    assert result["status_code"] == 400


def test_audit_read_rejects_bad_limit(backend):
    assert tools.audit_read(limit=0)["status_code"] == 400
    assert tools.audit_read(limit=500)["status_code"] == 400


def test_audit_read_rejects_other_agent(backend):
    result = tools.audit_read(agent="mentor-assistant")
    assert result["status_code"] == 400
    assert backend.calls == []


# --- permission_check --------------------------------------------------------


def test_auditor_can_read_audit_logs(backend):
    backend.role = "auditor"
    backend.user_id = "a1"
    result = tools.permission_check(action="read_audit_logs")
    assert result["status_code"] == 200
    assert result["allowed"] is True
    assert result["details"]["backend_authoritative"] is True


def test_auditor_cannot_view_student(backend):
    backend.role = "auditor"
    backend.user_id = "a1"
    result = tools.permission_check(action="view_student", resource_id="s1")
    assert result["allowed"] is False
    assert "RBAC_READ_NOT_GRANTED" in result["reason"]


def test_admin_can_view_student_in_same_branch(backend):
    result = tools.permission_check(action="view_student", resource_id="s1")
    assert result["allowed"] is True
    assert result["details"]["abac"]["checked"] is True
    assert result["details"]["abac"]["resource_branch"] == "b1"


def test_admin_blocked_by_abac_foreign_branch(backend):
    result = tools.permission_check(action="view_student", resource_id="s2")
    assert result["allowed"] is False
    assert "ABAC_BRANCH" in result["reason"]


def test_permission_check_student_not_found(backend):
    result = tools.permission_check(action="view_student", resource_id="nope")
    assert result["status_code"] == 404


def test_auditor_cannot_check_other_user(backend):
    backend.role = "auditor"
    backend.user_id = "a1"
    result = tools.permission_check(action="read_audit_logs", user_id="m1")
    assert result["status_code"] == 403
    assert result["details"]["rule"] == "RBAC_SUBJECT_SCOPE"


def test_permission_check_unknown_action(backend):
    result = tools.permission_check(action="drop_database")
    assert result["status_code"] == 400
    assert backend.calls == []


def test_permission_check_requires_resource_for_view_student(backend):
    assert tools.permission_check(action="view_student")["status_code"] == 400


def test_admin_can_update_staff(backend):
    result = tools.permission_check(action="update_staff", resource_id="m1")
    assert result["allowed"] is True


def test_auditor_cannot_update_staff(backend):
    backend.role = "auditor"
    backend.user_id = "a1"
    result = tools.permission_check(action="update_staff", resource_id="m1")
    assert result["allowed"] is False


# --- block_user --------------------------------------------------------------


def test_block_requires_confirmation(backend):
    result = tools.block_user(user_id="m1", reason="security policy violation")
    assert result["status_code"] == 428
    assert result["success"] is False
    assert backend.patched() == []
    assert backend.staff["m1"]["isActive"] is True


def test_block_denied_for_auditor_session(backend):
    backend.role = "auditor"
    backend.user_id = "a1"
    result = tools.block_user(user_id="m1", reason="security policy violation", confirm=True)
    assert result["status_code"] == 403
    assert result["details"]["rule"] == "RBAC_ADMIN_ONLY"
    assert backend.patched() == []


def test_block_denied_for_self(backend):
    result = tools.block_user(user_id="u-admin", reason="security policy violation", confirm=True)
    assert result["status_code"] == 403
    assert result["details"]["rule"] == "SELF_BLOCK"
    assert backend.patched() == []


def test_block_requires_meaningful_reason(backend):
    assert tools.block_user(user_id="m1", reason="qisqa", confirm=True)["status_code"] == 400
    assert backend.patched() == []


def test_block_unknown_user_returns_404(backend):
    result = tools.block_user(user_id="zzz", reason="security policy violation", confirm=True)
    assert result["status_code"] == 404
    assert result["success"] is False
    assert backend.patched() == []


def test_block_already_blocked_conflicts(backend):
    result = tools.block_user(user_id="m2", reason="security policy violation", confirm=True)
    assert result["status_code"] == 409
    assert result["status"] == "already_blocked"
    assert backend.patched() == []


def test_block_success_is_verified(backend):
    result = tools.block_user(user_id="m1", reason="takroriy qoida buzilishi", confirm=True)
    assert result["status_code"] == 200
    assert result["success"] is True
    assert result["status"] == "blocked"
    assert result["details"]["verified"] is True
    assert backend.staff["m1"]["isActive"] is False
    assert backend.patched() == [{"isActive": False}]
    assert backend.calls[-1][0] == "GET"  # holat qayta o'qildi


def test_block_writes_local_audit_log(backend, tmp_path):
    tools.block_user(user_id="m1", reason="takroriy qoida buzilishi", confirm=True)
    lines = tools.AUDIT_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    entry = json.loads(lines[-1])
    assert entry["action"] == "block_user"
    assert entry["decision"] == "BLOCKED"
    assert entry["details"]["target_user_id"] == "m1"
    assert "tok" not in tools.AUDIT_LOG_PATH.read_text(encoding="utf-8")


def test_block_unconfirmed_by_backend_is_not_success(backend):
    backend.patch_applies = False
    result = tools.block_user(user_id="m1", reason="takroriy qoida buzilishi", confirm=True)
    assert result["status_code"] == 502
    assert result["success"] is False
    assert result["status"] == "unverified"


def test_responses_do_not_leak_credentials(backend):
    outputs = [
        tools.audit_read(),
        tools.permission_check(action="read_audit_logs"),
        tools.block_user(user_id="m1", reason="takroriy qoida buzilishi", confirm=True),
    ]
    for payload in outputs:
        assert "tok" not in json.dumps(payload, ensure_ascii=False)
