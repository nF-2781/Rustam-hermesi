"""HR-S: human approval layer for write MCP actions.

The model never approves anything. A write tool only creates a *pending action*;
the HR manager approves or rejects it with an inline Telegram button
(approval_bot.py), and only then the backend write runs — once.

- Approvers: Telegram user ids in MARS_HR_MANAGER_TELEGRAM_IDS (comma separated).
- A pending action expires after MARS_APPROVAL_TTL_SECONDS (default 30 min).
- Every step goes to an append-only JSONL audit log; secrets never do.
- Generated passwords live only in the store's `secret` column until they are
  delivered privately, then the column is wiped. No tool result contains them.

TEST backend only: execution refuses any MARS_API_URL that is not localhost or
an explicit test host (MARS_APPROVAL_TEST_HOSTS).
"""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import string
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterator
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE / "state" / "pending_actions.test.sqlite3"
DEFAULT_AUDIT = HERE / "state" / "approval_audit.test.jsonl"
DEFAULT_TTL = 30 * 60

STATUSES = ("pending", "approved", "rejected", "expired", "executing", "executed", "failed")
SECRET_KEYS = {"password", "token", "secret", "passport", "card", "cardnumber"}


def _env_path(name: str, default: Path) -> Path:
    return Path(os.environ.get(name) or default)


def manager_ids() -> set[int]:
    """HR manager Telegram ids allowed to approve. Empty -> nobody can approve."""
    raw = os.environ.get("MARS_HR_MANAGER_TELEGRAM_IDS", "")
    return {int(x) for x in raw.replace(";", ",").split(",") if x.strip().lstrip("-").isdigit()}


def ttl_seconds() -> int:
    try:
        return max(60, int(os.environ.get("MARS_APPROVAL_TTL_SECONDS", DEFAULT_TTL)))
    except ValueError:
        return DEFAULT_TTL


def is_test_backend(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    extra = {h.strip().lower() for h in os.environ.get("MARS_APPROVAL_TEST_HOSTS", "").split(",") if h.strip()}
    return host in {"127.0.0.1", "localhost", "::1"} | extra or host.endswith(".test")


def generate_password(length: int = 14) -> str:
    """Server-side temporary password; the model never sees it."""
    alphabet = string.ascii_letters + string.digits
    while True:
        value = "".join(secrets.choice(alphabet) for _ in range(length - 2)) + secrets.choice("!@#$%") + secrets.choice(string.digits)
        if any(c.islower() for c in value) and any(c.isupper() for c in value):
            return value


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: ("***" if str(k).lower() in SECRET_KEYS else redact(v)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


class ApprovalStore:
    """SQLite store shared by the MCP process and the approval bot process."""

    def __init__(self, db_path: Path | None = None, audit_path: Path | None = None,
                 clock: Callable[[], float] = time.time):
        self.db_path = Path(db_path or _env_path("MARS_APPROVAL_DB", DEFAULT_DB))
        self.audit_path = Path(audit_path or _env_path("MARS_APPROVAL_AUDIT", DEFAULT_AUDIT))
        self.clock = clock
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS pending_actions (
                id TEXT PRIMARY KEY, action TEXT NOT NULL, summary TEXT NOT NULL,
                payload TEXT NOT NULL, secret TEXT, requested_by TEXT,
                status TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL,
                decided_by INTEGER, decided_at REAL, notified INTEGER DEFAULT 0,
                result TEXT)""")

    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        # sqlite3's own context manager only commits; this one also closes, so no
        # connection (and no Windows file lock) outlives the statement.
        db = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            yield db
        finally:
            db.close()

    def audit(self, event: str, action_id: str | None, **fields: Any) -> None:
        line = {"at": round(self.clock(), 3), "event": event, "pending_action_id": action_id, **redact(fields)}
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, ensure_ascii=False) + "\n")

    @staticmethod
    def public(row: sqlite3.Row | None) -> dict[str, Any] | None:
        """Row as the model/bot may see it: never the secret column."""
        if row is None:
            return None
        data = {k: row[k] for k in row.keys() if k != "secret"}
        data["payload"] = redact(json.loads(data["payload"]))
        data["result"] = json.loads(data["result"]) if data.get("result") else None
        return data

    def create(self, action: str, payload: dict[str, Any], summary: str,
               requested_by: str = "agent", secret: str | None = None) -> dict[str, Any]:
        now = self.clock()
        action_id = "pa_" + uuid.uuid4().hex[:12]
        with self._db() as db:
            db.execute("INSERT INTO pending_actions (id, action, summary, payload, secret, requested_by, status, created_at, expires_at)"
                       " VALUES (?,?,?,?,?,?,'pending',?,?)",
                       (action_id, action, summary, json.dumps(payload, ensure_ascii=False), secret, requested_by, now, now + ttl_seconds()))
        self.audit("created", action_id, action=action, summary=summary, requested_by=requested_by)
        return {"pending_action_id": action_id, "status": "pending_approval", "expires_at": now + ttl_seconds()}

    def get(self, action_id: str) -> dict[str, Any] | None:
        with self._db() as db:
            return self.public(db.execute("SELECT * FROM pending_actions WHERE id=?", (action_id,)).fetchone())

    def expire_due(self) -> list[str]:
        now = self.clock()
        with self._db() as db:
            ids = [r["id"] for r in db.execute("SELECT id FROM pending_actions WHERE status='pending' AND expires_at<=?", (now,))]
            for action_id in ids:
                db.execute("UPDATE pending_actions SET status='expired', secret=NULL WHERE id=? AND status='pending'", (action_id,))
        for action_id in ids:
            self.audit("expired", action_id)
        return ids

    def unnotified(self) -> list[dict[str, Any]]:
        self.expire_due()
        with self._db() as db:
            return [self.public(r) for r in db.execute("SELECT * FROM pending_actions WHERE status='pending' AND notified=0 ORDER BY created_at")]

    def mark_notified(self, action_id: str, chats: list[int]) -> None:
        with self._db() as db:
            db.execute("UPDATE pending_actions SET notified=1 WHERE id=?", (action_id,))
        self.audit("notified", action_id, chats=len(chats))

    def decide(self, action_id: str, telegram_user_id: int, approve: bool) -> dict[str, Any]:
        """Only an HR manager, only once, only before expiry. Returns {ok, reason, action}."""
        if telegram_user_id not in manager_ids():
            self.audit("denied_not_manager", action_id, telegram_user_id=telegram_user_id)
            return {"ok": False, "reason": "not_hr_manager", "action": self.get(action_id)}
        self.expire_due()
        new_status = "approved" if approve else "rejected"
        with self._db() as db:
            changed = db.execute(
                "UPDATE pending_actions SET status=?, decided_by=?, decided_at=? WHERE id=? AND status='pending' AND expires_at>?",
                (new_status, telegram_user_id, self.clock(), action_id, self.clock())).rowcount
            if not approve and changed:
                db.execute("UPDATE pending_actions SET secret=NULL WHERE id=?", (action_id,))
        current = self.get(action_id)
        if not changed:
            reason = "not_found" if current is None else f"already_{current['status']}"
            self.audit("decision_ignored", action_id, telegram_user_id=telegram_user_id, reason=reason)
            return {"ok": False, "reason": reason, "action": current}
        self.audit(new_status, action_id, telegram_user_id=telegram_user_id)
        return {"ok": True, "reason": new_status, "action": current}

    def take_secret(self, action_id: str) -> str | None:
        """Hand the secret to the private delivery step once, then wipe it."""
        with self._db() as db:
            row = db.execute("SELECT secret FROM pending_actions WHERE id=?", (action_id,)).fetchone()
            db.execute("UPDATE pending_actions SET secret=NULL WHERE id=?", (action_id,))
        return row["secret"] if row else None

    def _peek_secret(self, action_id: str) -> str | None:
        with self._db() as db:
            row = db.execute("SELECT secret FROM pending_actions WHERE id=?", (action_id,)).fetchone()
        return row["secret"] if row else None

    def finish(self, action_id: str, ok: bool, result: dict[str, Any]) -> None:
        with self._db() as db:
            db.execute("UPDATE pending_actions SET status=?, result=?, secret=CASE WHEN ? THEN secret ELSE NULL END"
                       " WHERE id=? AND status IN ('approved','executing')",
                       ("executed" if ok else "failed", json.dumps(redact(result), ensure_ascii=False), 1 if ok else 0, action_id))
        self.audit("executed" if ok else "failed", action_id, status=result.get("status"), message=result.get("message"))


# ---------------------------------------------------------------- executors
# action -> async fn(api, payload, secret) -> backend result. They run only from
# execute_approved(), i.e. after a human pressed "Tasdiqlash".
Executor = Callable[[Any, dict[str, Any], str | None], Awaitable[dict[str, Any]]]


async def _staff_create(api, payload, secret):
    body = {k: payload[k] for k in ("role", "firstname", "lastname", "phone", "email", "grade") if payload.get(k)}
    if payload.get("group_ids"):
        body["groupIds"] = payload["group_ids"]
    body["password"] = secret
    return await api.post("/api/branch/staff-accounts", body)


async def _staff_block(api, payload, _secret):
    return await api.patch(f"/api/branch/staff-accounts/{payload['role']}/{payload['staff_id']}", {"isActive": False})


async def _staff_offboard(api, payload, _secret):
    path = f"/api/branch/staff-accounts/{payload['role']}/{payload['staff_id']}"
    first = await api.patch(path, {"isActive": False})
    if not first.get("success"):
        return first
    second = await api.patch(path, {"groupIds": []})
    return {**second, "steps": ["account_disable", "groups_detach" if second.get("success") else "groups_detach_failed"],
            "success": bool(second.get("success")),
            "message": "Akkaunt yopildi va guruhlardan chiqarildi" if second.get("success") else
                       "Akkaunt yopildi, lekin guruhlardan chiqarilmadi — qo'lda tekshiring"}


EXECUTORS: dict[str, Executor] = {
    "staff_create": _staff_create,
    "staff_block": _staff_block,
    "staff_offboard": _staff_offboard,
}


async def execute_approved(store: ApprovalStore, api, action_id: str) -> dict[str, Any]:
    """Run the backend write for an approved action exactly once."""
    action = store.get(action_id)
    if not action or action["status"] != "approved":
        return {"success": False, "status": 409, "message": "Amal tasdiqlanmagan yoki allaqachon bajarilgan", "source": "approval"}
    if not is_test_backend(getattr(api, "base_url", "")):
        result = {"success": False, "status": 403, "message": "TEST backend emas — yozilmadi", "source": "approval"}
        store.finish(action_id, False, result)
        return result
    executor = EXECUTORS.get(action["action"])
    if executor is None:
        result = {"success": False, "status": 400, "message": f"Noma'lum amal: {action['action']}", "source": "approval"}
        store.finish(action_id, False, result)
        return result
    with store._db() as db:  # claim approved -> executing: a double press cannot run it twice
        claimed = db.execute("UPDATE pending_actions SET status='executing' WHERE id=? AND status='approved'",
                             (action_id,)).rowcount
    if not claimed:
        return {"success": False, "status": 409, "message": "Amal allaqachon bajarilmoqda", "source": "approval"}
    payload = json.loads(_raw_payload(store, action_id))
    result = await executor(api, payload, store._peek_secret(action_id))
    store.finish(action_id, bool(result.get("success")), result)
    return redact(result)


def _raw_payload(store: ApprovalStore, action_id: str) -> str:
    with store._db() as db:
        return db.execute("SELECT payload FROM pending_actions WHERE id=?", (action_id,)).fetchone()["payload"]
