"""MARS LMS — audit va xavfsizlik domeni uchun MCP server (stdio).

`digital-org/agents/05-auditor-security/` agentining uchta tool'i:

- `audit_read`        — `GET /api/branch/audit-logs` (filial amallari tarixi).
- `permission_check`  — RBAC (`rbac_matrix.json`) + ABAC (filial/mansublik) tekshiruvi,
                        identity faqat `GET /api/auth/me` dan olinadi.
- `block_user`        — `PATCH /api/branch/staff-accounts/{role}/{id}` + `isActive: false`
                        (admin sessiyasi + `confirm=true` + `reason` majburiy).

Qoidalar (mavjud serverlar bilan bir xil):
- `stdout` faqat JSON-RPC uchun; loglar `stderr` ga.
- Token xotirada (`lms_client.LMSClient`), diskka va logga chiqmaydi.
- Har javob yagona konvertda: `error/status_code/message/endpoint/details`.
- Swagger'da yo'q endpoint ishlatilmaydi va o'ylab topilmaydi.

Muhim cheklovlar (halol):
- `GET /api/branch/audit-logs` Swagger'da **query parametrlarini e'lon qilmaydi**
  (javob: "logs va pagination"). Shu sababli `user_id`, `from`, `to` filtrlari
  serverdan olingan yozuvlar ustida **lokal** qo'llanadi. Parametrlar backendga
  yuborilmaydi.
- Swagger'da maxsus "permission" endpointi **yo'q**. `permission_check` — oldindan
  tekshiruv (advisory): loyihaning `rbac_matrix.json` matritsasi + real backenddan
  olingan identity/filial ma'lumoti. Yakuniy qaror baribir backendda (403).
- Swagger'da "block user" endpointi **yo'q**. Yagona real mexanizm — xodim
  akkauntini `isActive: false` qilish. O'quvchini bloklash imkoniyati yo'q
  (`PATCH /api/branch/students/{id}` statusi `active/frozen/left/graduated` —
  bu xavfsizlik bloki emas), shu sababli o'quvchi uchun tool muvaffaqiyat
  qaytarmaydi.

Ishga tushirish (Hermes `config.yaml`):

    command: ${MARS_MCP_PYTHON}
    args:    ["…/mcp-servers/mars_lms/audit_tools.py"]
"""

from __future__ import annotations

import functools
import json
import logging
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional

_SERVER_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _SERVER_DIR.parents[1]
if str(_SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVER_DIR))
sys.path.insert(0, str(_REPO_ROOT / "digital-org" / "security"))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from lms_client import LMSClient, LMSError, envelope  # noqa: E402
from security_sandbox import Decision, check  # noqa: E402

try:  # jurnal moduli mavjud bo'lmasa tool ishlamaydi, lekin server ko'tariladi
    from audit_log import record as audit_record  # noqa: E402
except ImportError:  # pragma: no cover - himoya
    audit_record = None  # type: ignore[assignment]

logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("mars_lms.audit_tools")

CLIENT = LMSClient()

SERVER_AGENT = "auditor-security"
AUDIT_LOG_PATH = Path(
    __import__("os").environ.get("MARS_AUDIT_LOG", str(_REPO_ROOT / "digital-org" / "state" / "audit.jsonl"))
)
RBAC_MATRIX_PATH = _REPO_ROOT / "digital-org" / "security" / "rbac_matrix.json"

# Swagger'da mavjud endpointlar (boshqa manba ishlatilmaydi).
EP_AUDIT_LOGS = "/api/branch/audit-logs"
EP_AUTH_ME = "/api/auth/me"
EP_STAFF_ACCOUNTS = "/api/branch/staff-accounts"
EP_STAFF_ACCOUNT = "/api/branch/staff-accounts/{role}/{id}"
EP_STUDENT = "/api/branch/students/{id}"

# Swagger: PATCH /api/branch/staff-accounts/{role}/{id} → role enum.
STAFF_ROLES = ("auditor", "bm", "tutor", "intern", "mentor")
ADMIN_ROLES = {"admin", "owner"}

# Backend roli → rbac_matrix.json agent kaliti.
ROLE_TO_AGENT = {
    "admin": "branch-manager",
    "owner": "ceo-strategist",
    "bm": "branch-manager",
    "auditor": "auditor-security",
    "mentor": "mentor-assistant",
    "tutor": "tutor-intern",
    "intern": "tutor-intern",
    "student": "student-parent",
    "parent": "student-parent",
}

# Tool action → haqiqiy Swagger endpoint.
ACTIONS: dict[str, tuple[str, str]] = {
    "read_audit_logs": ("GET", EP_AUDIT_LOGS),
    "read_attendance": ("GET", "/api/branch/attendance"),
    "view_student": ("GET", EP_STUDENT),
    "view_staff": ("GET", EP_STAFF_ACCOUNTS),
    "update_staff": ("PATCH", EP_STAFF_ACCOUNT),
    "resolve_attendance": ("POST", "/api/branch/attendance/{id}/resolve"),
    "read_workspace": ("GET", "/api/workspace/overview"),
    "read_finance": ("GET", "/api/finance/overview"),
    "write_payment": ("POST", "/api/branch/payments"),
}

# Resursi mansublik tekshiriladigan actionlar.
STUDENT_ACTIONS = {"view_student"}
STAFF_ACTIONS = {"view_staff", "update_staff"}

mcp = FastMCP(
    "mars-audit",
    instructions=(
        "MARS LMS audit va xavfsizlik tool'lari (`auditor-security` agenti uchun). "
        "Avval `audit_login` (yoki umumiy sessiya) ochiladi. `audit_read` — loglarni o'qiydi; "
        "`permission_check` — RBAC/ABAC oldindan tekshiruvi (yakuniy qaror backendda); "
        "`block_user` — faqat **admin sessiyasi** + `confirm=true` + `reason` bilan xodim "
        "akkauntini bloklaydi. 403 — ruxsat yo'q, 428 — tasdiq kerak (amal bajarilmadi), "
        "409 — holat to'qnashdi."
    ),
)


# ---------------------------------------------------------------------------
# Umumiy yordamchilar
# ---------------------------------------------------------------------------


def tool_guard(func):
    """Kutilmagan xatoni ham yagona konvertga aylantiradi."""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except LMSError as exc:
            return _as_envelope(exc.as_envelope())
        except ValueError as exc:
            return _as_envelope(envelope(error=str(exc), status_code=400, message=str(exc), endpoint="local"))
        except Exception as exc:  # noqa: BLE001 - agentga aniq xabar muhim
            logger.exception("tool xatosi: %s", func.__name__)
            return _as_envelope(
                envelope(
                    error=f"Kutilmagan server xatosi: {type(exc).__name__}",
                    status_code=500,
                    message="Tool ichida kutilmagan xato. Parametrlarni tekshirib qayta urinib ko'ring.",
                    endpoint="local",
                )
            )

    return wrapper


def _as_envelope(payload: dict) -> dict:
    """Konvertga `success` maydonini qo'shadi (muvaffaqiyat = xatosiz javob)."""
    payload["success"] = payload.get("error") is None
    return payload


def _blocked(decision: Decision, endpoint: str) -> dict:
    """Guardrail qarorini konvertga aylantiradi (428 = tasdiq, 403 = rad)."""
    if decision.requires_approval:
        return _as_envelope(
            envelope(
                error=f"HUMAN_APPROVAL: {decision.reason}",
                status_code=428,
                message="Amal bajarilmadi: inson tasdig'i kerak.",
                endpoint=endpoint,
                details={"guardrail": decision.as_dict(), "requires_approval": True},
            )
        )
    return _as_envelope(
        envelope(
            error=f"{decision.rule}: {decision.reason}",
            status_code=403,
            message="Amal guardrail tomonidan bloklandi.",
            endpoint=endpoint,
            details={"guardrail": decision.as_dict(), "requires_approval": False},
        )
    )


def _require_agent(agent: str) -> None:
    if str(agent or "").strip() != SERVER_AGENT:
        raise ValueError(f"`agent` faqat `{SERVER_AGENT}` bo'lishi mumkin (bu server shu agentga biriktirilgan).")


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _clean_id(value: Any, name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"`{name}` majburiy.")
    if len(text) > 128 or not re.fullmatch(r"[A-Za-z0-9_.:@-]+", text):
        raise ValueError(f"`{name}` formati noto'g'ri (harf, raqam, `_ . : @ -`).")
    return text


def _iso_date(value: Any, name: str) -> Optional[str]:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = date.fromisoformat(text[:10])
    except ValueError:
        raise ValueError(f"`{name}` `YYYY-MM-DD` formatida bo'lishi kerak (masalan 2026-12-01).")
    return parsed.isoformat()


def _pick(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def _dict_or_empty(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


# ---------------------------------------------------------------------------
# Identity — faqat backenddan (foydalanuvchi kiritgan rol hisobga olinmaydi)
# ---------------------------------------------------------------------------


def _identity() -> dict:
    """`GET /api/auth/me` orqali ishonchli sessiya identitysini qaytaradi.

    Foydalanuvchi yuborgan `role`/`userId` hech qachon ishonch manbai bo'lmaydi;
    rol va filial faqat backend javobidan (yoki login javobidan) olinadi.

    Returns:
        dict: `user_id`, `role`, `branch_id`, `source`.
    """
    payload = CLIENT.get(EP_AUTH_ME)
    body = _dict_or_empty(payload)
    user = _dict_or_empty(_pick(body, "user", "admin", "staff", "profile", "data")) or body

    role = _norm(_pick(user, "role", "type")) or _norm(_pick(body, "role")) or _norm(CLIENT.authenticated_role)
    user_id = _pick(user, "_id", "id", "userId", "staffId") or _pick(body, "userId")
    branch = _pick(user, "branch", "branchId") or _pick(body, "branch")
    branch_id = (branch.get("_id") or branch.get("id")) if isinstance(branch, dict) else branch
    if not branch_id:
        branch_id = (CLIENT.branch or {}).get("_id") or (CLIENT.user or {}).get("branch")

    return {
        "user_id": str(user_id) if user_id else "",
        "role": role,
        "branch_id": str(branch_id) if branch_id else "",
        "source": EP_AUTH_ME,
    }


def _is_admin(identity: Mapping[str, Any]) -> bool:
    return _norm(identity.get("role")) in ADMIN_ROLES


def _deny(status_code: int, rule: str, reason: str, endpoint: str, extra: Optional[dict] = None) -> dict:
    details = {"rule": rule, "reason": reason}
    details.update(extra or {})
    return _as_envelope(
        envelope(
            error=f"{rule}: {reason}",
            status_code=status_code,
            message=reason,
            endpoint=endpoint,
            details=details,
        )
    )


# ---------------------------------------------------------------------------
# RBAC matritsasi (loyihaning rbac_matrix.json fayli)
# ---------------------------------------------------------------------------


def _load_matrix() -> dict:
    try:
        return json.loads(RBAC_MATRIX_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:  # pragma: no cover - fayl doim mavjud
        logger.error("rbac_matrix.json o'qilmadi: %s", type(exc).__name__)
        return {}


def _path_match(pattern: str, path: str) -> bool:
    """`/api/branch/students/{id}` va `/api/finance/*` shakllarini yo'lga solishtiradi."""
    pat = str(pattern or "").strip().split("?")[0]
    if not pat:
        return False
    if pat.endswith("/*"):
        prefix = pat[:-1]
        return path == pat[:-2] or path.startswith(prefix)
    if pat == "*":
        return True
    pieces = re.split(r"\{[^}]*\}", pat)
    regex = "[^/]+".join(re.escape(piece) for piece in pieces)
    if re.fullmatch(regex, path) is not None:
        return True
    # Matritsadagi kolleksiya yo'li sub-yo'llarni ham qamraydi:
    # `/api/branch/students` → `/api/branch/students/s1` (segment chegarasi bilan).
    if "{" not in pat and path.startswith(pat.rstrip("/") + "/"):
        return True
    return False


def _entry_match(entry: str, method: str, path: str) -> bool:
    """`GET /api/x` yoki `/api/x` ko'rinishidagi matritsa yozuvini tekshiradi."""
    text = re.sub(r"\s*\([^)]*\)\s*", " ", str(entry or "")).strip()
    if not text:
        return False
    head, _, rest = text.partition(" ")
    methods = [part.strip().upper() for part in head.split("/")]
    known = ("GET", "POST", "PUT", "PATCH", "DELETE")
    if rest.strip() and all(part in known for part in methods):
        return method.upper() in methods and _path_match(rest.strip(), path)
    return _path_match(text, path)


def _rbac_decide(matrix_agent: str, method: str, path: str) -> tuple[bool, str]:
    """RBAC: deny → write/read ruxsati → standart rad."""
    matrix = _load_matrix()
    rows = _dict_or_empty(matrix.get("agents"))
    row = _dict_or_empty(rows.get(matrix_agent))
    if not row:
        return False, f"`{matrix_agent}` rbac_matrix.json da yo'q — standart `deny`"

    for entry in row.get("deny") or []:
        if _entry_match(str(entry), method, path):
            return False, f"RBAC_DENY: `{matrix_agent}` uchun `{entry}` taqiqlangan"

    writes = [str(item) for item in (row.get("write") or [])]
    reads = [str(item) for item in (row.get("read") or [])]
    if method.upper() == "GET":
        for entry in reads:
            if _entry_match(entry, method, path):
                return True, f"RBAC_ALLOW: `{matrix_agent}` `{entry}` ni o'qiydi"
        return False, f"RBAC_READ_NOT_GRANTED: `{matrix_agent}` o'qish ro'yxatida `{path}` yo'q"

    for entry in writes:
        if _entry_match(entry, method, path):
            return True, f"RBAC_ALLOW: `{matrix_agent}` `{entry}` ni yozadi"
    return False, f"RBAC_WRITE_NOT_GRANTED: `{matrix_agent}` yozuv ro'yxatida `{path}` yo'q"


# ---------------------------------------------------------------------------
# Audit log normalizatsiyasi
# ---------------------------------------------------------------------------

_AUDIT_LIST_KEYS = (
    "logs",
    "auditLogs",
    "audit_logs",
    "items",
    "entries",
    "records",
    "rows",
    "results",
    "data",
)
_USER_KEYS = (
    "userId",
    "user_id",
    "user",
    "actor",
    "actorId",
    "admin",
    "adminId",
    "staff",
    "createdBy",
    "performedBy",
    "by",
)
_ENTITY_KEYS = ("student", "studentId", "target", "targetId", "entity", "resource", "resourceId")
_TIME_KEYS = ("createdAt", "created_at", "timestamp", "date", "ts", "at", "time")


def _extract_list(payload: Any) -> list[dict]:
    """Backend javobidan yozuvlar ro'yxatini topadi (turli javob shakllari uchun)."""
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    body = _dict_or_empty(payload)
    for key in _AUDIT_LIST_KEYS:
        value = body.get(key)
        if isinstance(value, list):
            return [row for row in value if isinstance(row, dict)]
        if isinstance(value, dict):
            nested = _extract_list(value)
            if nested:
                return nested
    for value in body.values():
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return [row for row in value if isinstance(row, dict)]
    return []


def _value_id(value: Any) -> str:
    if isinstance(value, dict):
        inner = _pick(value, "_id", "id", "userId")
        return str(inner) if inner else ""
    if isinstance(value, (str, int)):
        return str(value)
    return ""


def _record_ids(entry: Mapping[str, Any]) -> set[str]:
    found: set[str] = set()
    for key in _USER_KEYS + _ENTITY_KEYS:
        if key in entry:
            ident = _value_id(entry[key])
            if ident:
                found.add(ident)
    return found


def _record_time(entry: Mapping[str, Any]) -> Optional[datetime]:
    for key in _TIME_KEYS:
        raw = entry.get(key)
        if not isinstance(raw, (str, int, float)):
            continue
        if isinstance(raw, (int, float)):
            try:
                return datetime.fromtimestamp(float(raw) / (1000 if raw > 1e11 else 1), tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                continue
        text = str(raw).strip()
        if not text:
            continue
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            continue
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _paginate(rows: list, limit: int, offset: int) -> tuple[list, dict]:
    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))
    page = rows[offset: offset + limit]
    return page, {
        "total": len(rows),
        "returned": len(page),
        "offset": offset,
        "limit": limit,
        "has_more": offset + len(page) < len(rows),
        "next_offset": offset + len(page) if offset + len(page) < len(rows) else None,
    }


# ---------------------------------------------------------------------------
# Xodim akkauntlari normalizatsiyasi
# ---------------------------------------------------------------------------


def _staff_rows(payload: Any, role_hint: str = "") -> list[dict]:
    """`GET /api/branch/staff-accounts` javobini yagona ro'yxatga keltiradi."""

    def flatten(node: Any, hint: str = "") -> list[dict]:
        rows: list[dict] = []
        if isinstance(node, list):
            for item in node:
                rows.extend(flatten(item, hint))
            return rows
        body = _dict_or_empty(node)
        if not body:
            return rows
        ident = _pick(body, "_id", "id", "userId")
        if ident and ("role" in body or hint):
            role = _norm(_pick(body, "role", "type")) or hint
            active = _pick(body, "isActive", "active", "enabled")
            status = _norm(_pick(body, "status"))
            branch = _pick(body, "branch", "branchId")
            rows.append(
                {
                    "user_id": str(ident),
                    "role": role.rstrip("s"),
                    "is_active": bool(active) if active is not None else (status != "inactive" if status else None),
                    "branch_id": str((branch.get("_id") or branch.get("id")) if isinstance(branch, dict) else (branch or "")) or "",
                }
            )
        for key, value in body.items():
            if isinstance(value, (list, dict)):
                rows.extend(flatten(value, _norm(key).rstrip("s") if _norm(key) not in ("data", "staff", "accounts") else hint))
        return rows

    deduped: dict[str, dict] = {}
    for row in flatten(payload, role_hint):
        deduped.setdefault(f"{row['user_id']}|{row['role']}", row)
    return list(deduped.values())


def _find_staff(user_id: str) -> Optional[dict]:
    payload = CLIENT.get(EP_STAFF_ACCOUNTS)
    for row in _staff_rows(payload):
        if row["user_id"] == str(user_id):
            return row
    return None


# ---------------------------------------------------------------------------
# TOOL 1 — audit_read
# ---------------------------------------------------------------------------


@mcp.tool()
@tool_guard
def audit_read(
    agent: str = SERVER_AGENT,
    user_id: str = "",
    from_date: str = "",
    to_date: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    """Filial audit loglarini o'qiydi (`GET /api/branch/audit-logs`) va filtrlaydi.

    Swagger bu endpoint uchun query parametrlarini e'lon qilmaydi, shu sababli
    `user_id`, `from_date`, `to_date` filtrlari serverdan olingan yozuvlar ustida
    **lokal** qo'llanadi va backendga yuborilmaydi. Sahifalash ham lokal.

    Args:
        agent: Faqat `auditor-security` (server shu agentga biriktirilgan).
        user_id: Foydalanuvchi/resurs ID bo'yicha filtr (ixtiyoriy).
        from_date: Boshlanish sanasi `YYYY-MM-DD` (ixtiyoriy, shu kun kiradi).
        to_date: Tugash sanasi `YYYY-MM-DD` (ixtiyoriy, shu kun kiradi).
        limit: Sahifadagi yozuvlar soni (1-200).
        offset: Sahifalash uchun boshlang'ich indeks.

    Returns:
        envelope + `success`, `data` (filtrlangan yozuvlar), `details`:
        `logs`, `pagination`, `filters`, `meta`.

    Xatolar:
        400 — sana/limit formati noto'g'ri yoki `from_date > to_date`.
        403 — guardrail/agent ruxsati yo'q.
        401/404/5xx — backend xatosi `lms_client` matni bilan qaytadi.
    """
    _require_agent(agent)
    start = _iso_date(from_date, "from_date")
    end = _iso_date(to_date, "to_date")
    if start and end and start > end:
        raise ValueError("`from_date` `to_date` dan katta bo'lmasligi kerak.")
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("`limit` 1 dan 200 gacha butun son bo'lishi kerak.")
    if not isinstance(offset, int) or offset < 0:
        raise ValueError("`offset` 0 yoki musbat butun son bo'lishi kerak.")
    target_id = _clean_id(user_id, "user_id") if user_id else ""

    decision = check(SERVER_AGENT, "GET", EP_AUDIT_LOGS, {"user_id": target_id, "from_date": start, "to_date": end})
    if not decision.allowed:
        return _blocked(decision, EP_AUDIT_LOGS)

    payload = CLIENT.get(EP_AUDIT_LOGS)
    entries = _extract_list(payload)

    matched: list[dict] = []
    undated = 0
    for entry in entries:
        if target_id and target_id not in _record_ids(entry):
            continue
        if start or end:
            moment = _record_time(entry)
            if moment is None:
                undated += 1
                continue
            day = moment.astimezone(timezone.utc).date().isoformat()
            if start and day < start:
                continue
            if end and day > end:
                continue
        matched.append(entry)

    page, pagination = _paginate(matched, limit, offset)
    return _as_envelope(
        envelope(
            message=f"Audit loglar olindi: {len(page)}/{len(entries)} yozuv",
            endpoint=EP_AUDIT_LOGS,
            details={
                "logs": page,
                "pagination": pagination,
                "filters": {
                    "user_id": target_id or None,
                    "from": start,
                    "to": end,
                    "applied": "local" if (target_id or start or end) else "none",
                },
                "meta": {
                    "backend_records": len(entries),
                    "undated_excluded": undated,
                    "pagination": "local",
                    "note": (
                        "Swagger bu endpoint uchun query parametrlarini e'lon qilmaydi; "
                        "filtr va sahifalash serverdan olingan yozuvlar ustida bajarildi."
                    ),
                },
            },
        )
        | {"data": page}
    )


# ---------------------------------------------------------------------------
# TOOL 2 — permission_check
# ---------------------------------------------------------------------------


@mcp.tool()
@tool_guard
def permission_check(
    user_id: str = "",
    action: str = "",
    resource_id: str = "",
    agent: str = SERVER_AGENT,
    branch_id: str = "",
) -> dict:
    """Ruxsatni oldindan tekshiradi: RBAC (`rbac_matrix.json`) + ABAC (filial/mansublik).

    Ishonch zanjiri: rol va filial faqat `GET /api/auth/me` dan olinadi.
    Foydalanuvchi yuborgan rol qabul qilinmaydi (`role` parametri umuman yo'q).
    Bu tekshiruv **advisory**: yakuniy qaror backendda (403) qoladi.

    `user_id` bo'sh bo'lsa — tekshiriluvchi sessiya egasi. Boshqa foydalanuvchi
    ruxsatini faqat admin/owner sessiyasi tekshira oladi. RBAC kaliti sub'ektning
    backenddan olingan roli (`ROLE_TO_AGENT`); `agent` — faqat server doirasi.

    Args:
        user_id: Tekshiriluvchi foydalanuvchi ID (ixtiyoriy).
        action: Amal nomi (`ACTIONS`): `read_audit_logs`, `view_student`,
            `view_staff`, `update_staff`, `resolve_attendance`, `read_attendance`,
            `read_workspace`, `read_finance`, `write_payment`.
        resource_id: Resurs ID (`view_student`, `update_staff` uchun majburiy).
        agent: Chaqiruvchi agent (`auditor-security`); RBAC kaliti sifatida ishlatiladi.
        branch_id: Tekshiriladigan filial (ixtiyoriy; berilmasa resurs filiali olinadi).

    Returns:
        envelope + `success`, `allowed`, `reason`, `details`:
        `identity`, `rbac`, `abac`, `backend_authoritative`.

    Xatolar:
        400 — `action` noma'lum yoki majburiy parametr yo'q.
        401 — sessiya/identity olinmadi.
        403 — rad etilgan (RBAC/ABAC) yoki boshqa foydalanuvchini tekshirishga ruxsat yo'q.
        404 — `resource_id` backendda topilmadi.
    """
    action_key = _norm(action)
    if not action_key:
        raise ValueError(f"`action` majburiy. Ruxsat etilgan: {', '.join(sorted(ACTIONS))}.")
    if action_key not in ACTIONS:
        raise ValueError(f"`action` noma'lum: `{action_key}`. Ruxsat etilgan: {', '.join(sorted(ACTIONS))}.")
    _require_agent(agent)

    method, path_template = ACTIONS[action_key]
    resource = _clean_id(resource_id, "resource_id") if resource_id else ""
    if action_key in STUDENT_ACTIONS and not resource:
        raise ValueError(f"`{action_key}` uchun `resource_id` (o'quvchi ID) majburiy.")
    if action_key == "update_staff" and not resource:
        raise ValueError("`update_staff` uchun `resource_id` (xodim ID) majburiy.")
    path = path_template.replace("{id}", resource or "{id}")

    identity = _identity()
    if not identity.get("role"):
        return _deny(401, "IDENTITY_UNKNOWN", "Sessiya roli aniqlanmadi (`GET /api/auth/me`).", EP_AUTH_ME)

    subject_id = _clean_id(user_id, "user_id") if user_id else identity["user_id"]
    same_subject = bool(subject_id) and subject_id == identity["user_id"]
    if not same_subject and not _is_admin(identity):
        return _deny(
            403,
            "RBAC_SUBJECT_SCOPE",
            "Boshqa foydalanuvchi ruxsatini tekshirish uchun admin/owner sessiyasi kerak.",
            EP_AUTH_ME,
            {"requested_user_id": subject_id or None, "session_role": identity["role"]},
        )

    # RBAC kaliti — sub'ektning backenddan olingan roli (agent nomi ishonch manbai emas).
    subject_role = _norm(identity["role"])
    if not same_subject:
        # Boshqa foydalanuvchi: rol xodim ro'yxatidan (`GET /api/branch/staff-accounts`) olinadi.
        staff = _find_staff(subject_id)
        subject_role = _norm((staff or {}).get("role")) or subject_role
    matrix_agent = ROLE_TO_AGENT.get(subject_role, "") or agent
    if not matrix_agent:
        return _deny(
            403,
            "RBAC_UNKNOWN_SUBJECT",
            "Tekshiriluvchi foydalanuvchining roli aniqlanmadi — standart `deny`.",
            EP_STAFF_ACCOUNTS,
        )

    allowed, rbac_reason = _rbac_decide(matrix_agent, method, path)

    abac: dict[str, Any] = {"checked": False, "resource_branch": None, "actor_branch": identity["branch_id"] or None}
    reason = rbac_reason
    endpoint = path_template

    if allowed and action_key in STUDENT_ACTIONS:
        endpoint = path
        payload = _dict_or_empty(CLIENT.get(path))
        student = _dict_or_empty(_pick(payload, "student", "data")) or payload
        if not student:
            return _deny(404, "RESOURCE_NOT_FOUND", f"O'quvchi topilmadi: {resource}.", path)
        branch = _pick(student, "branch", "branchId")
        resource_branch = (branch.get("_id") or branch.get("id")) if isinstance(branch, dict) else branch
        resource_branch = str(resource_branch or "") or None
        abac = {"checked": True, "resource_branch": resource_branch, "actor_branch": identity["branch_id"] or None}
        if identity["branch_id"] and resource_branch and str(resource_branch) != str(identity["branch_id"]):
            allowed = False
            reason = f"ABAC_BRANCH: resurs filiali {resource_branch} ≠ sessiya filiali {identity['branch_id']}"

    if allowed and action_key in STAFF_ACTIONS and resource and action_key == "update_staff":
        endpoint = EP_STAFF_ACCOUNT
        staff = _find_staff(resource)
        if staff is None:
            return _deny(404, "RESOURCE_NOT_FOUND", f"Xodim topilmadi: {resource}.", EP_STAFF_ACCOUNTS)
        abac = {
            "checked": True,
            "resource_branch": staff.get("branch_id") or "branch-scoped endpoint",
            "actor_branch": identity["branch_id"] or None,
            "is_active": staff.get("is_active"),
        }

    if branch_id and identity["branch_id"] and str(branch_id) != str(identity["branch_id"]):
        allowed = False
        reason = f"ABAC_BRANCH: so'ralgan filial {branch_id} ≠ sessiya filiali {identity['branch_id']}"
        abac["requested_branch"] = str(branch_id)

    if action_key == "update_staff" and not _is_admin(identity):
        allowed = False
        reason = "RBAC_ADMIN_ONLY: xodim akkauntini o'zgartirish faqat admin/owner sessiyasida."

    if action_key == "write_payment" and allowed:
        decision = check(SERVER_AGENT, method, path, {"amount": 0})
        if not decision.allowed:
            allowed = False
            reason = f"{decision.rule}: {decision.reason}"

    return _as_envelope(
        envelope(
            message="Ruxsat berildi" if allowed else "Ruxsat berilmadi",
            endpoint=endpoint,
            details={
                "allowed": allowed,
                "reason": reason,
                "identity": {"user_id": identity["user_id"], "role": identity["role"], "branch_id": identity["branch_id"]},
                "subject": {"user_id": subject_id or None, "matrix_agent": matrix_agent, "same_as_session": same_subject},
                "rbac": {"matrix_agent": matrix_agent, "method": method, "path": path},
                "abac": abac,
                "backend_authoritative": True,
                "note": (
                    "Bu oldindan tekshiruv. Yakuniy ruxsatni backend beradi: 403 javobi "
                    "bu tool ruxsat bergan bo'lsa ham amalni to'xtatadi."
                ),
            },
        )
        | {"allowed": allowed, "reason": reason}
    )


# ---------------------------------------------------------------------------
# TOOL 3 — block_user
# ---------------------------------------------------------------------------


def _audit_block(user_id: str, role: str, actor: Mapping[str, Any], reason: str, outcome: str, status: Optional[int]) -> None:
    """Bloklash urinishini lokal jurnalga yozadi (token/PII yozilmaydi)."""
    if audit_record is None:
        return
    try:
        audit_record(
            AUDIT_LOG_PATH,
            agent=SERVER_AGENT,
            action="block_user",
            tool="block_user",
            method="PATCH",
            endpoint=EP_STAFF_ACCOUNT,
            status_code=int(status or 0),
            branch_id=actor.get("branch_id") or None,
            decision=outcome,
            details={"target_user_id": user_id, "target_role": role, "reason": reason},
        )
    except OSError as exc:  # pragma: no cover - jurnal yordamchi qatlam
        logger.warning("audit jurnal yozilmadi: %s", type(exc).__name__)


@mcp.tool()
@tool_guard
def block_user(
    user_id: str = "",
    reason: str = "",
    confirm: bool = False,
    role: str = "",
    agent: str = SERVER_AGENT,
) -> dict:
    """Xodim akkauntini bloklaydi (`PATCH /api/branch/staff-accounts/{role}/{id}` → `isActive: false`).

    Xavfsizlik shartlari (hammasi bajarilishi shart):
    - sessiya roli `admin` yoki `owner` bo'lishi kerak (rol `GET /api/auth/me` dan olinadi);
    - `confirm=True` — inson tasdig'i; bo'lmasa amal bajarilmaydi (428);
    - `reason` kamida 10 belgi;
    - xodim sessiya filialiga tegishli bo'lishi kerak (ABAC — `staff-accounts` ro'yxati orqali);
    - o'zini bloklash taqiqlangan;
    - allaqachon bloklangan akkaunt → 409 (konflikt).

    O'quvchini bloklash bu tool bilan **mumkin emas**: Swagger'da bunday endpoint yo'q
    va tool yolg'on muvaffaqiyat qaytarmaydi.

    Args:
        user_id: Bloklanadigan xodim ID (majburiy).
        reason: Sabab (majburiy, >= 10 belgi) — lokal audit jurnaliga yoziladi.
        confirm: Inson tasdig'i. `True` bo'lmasa amal bajarilmaydi.
        role: Xodim roli (`auditor`, `bm`, `tutor`, `intern`, `mentor`); bo'sh bo'lsa
            `staff-accounts` ro'yxatidan aniqlanadi.
        agent: Faqat `auditor-security`.

    Returns:
        envelope + `success`, `userId`, `status` (`blocked`), `details`:
        `previous_state`, `new_state`, `verified`, `audit`.

    Xatolar:
        400 — parametr yoki `reason` formati noto'g'ri.
        403 — admin sessiyasi yo'q, o'zini bloklash, guardrail rad etdi.
        404 — xodim topilmadi.
        409 — akkaunt allaqachon bloklangan.
        428 — `confirm=True` berilmagan (amal bajarilmadi).
        5xx — backend/tekshiruv xatosi; muvaffaqiyat qaytarilmaydi.
    """
    _require_agent(agent)
    target_id = _clean_id(user_id, "user_id")
    text = str(reason or "").strip()
    if len(text) < 10:
        raise ValueError("`reason` majburiy va kamida 10 belgi bo'lishi kerak.")
    role_hint = _norm(role)
    if role_hint and role_hint not in STAFF_ROLES:
        raise ValueError(f"`role` ruxsat etilgan qiymatlardan biri bo'lishi kerak: {', '.join(STAFF_ROLES)}.")

    identity = _identity()
    if not _is_admin(identity):
        _audit_block(target_id, role_hint, identity, text, "RBAC_DENIED", 403)
        return _deny(
            403,
            "RBAC_ADMIN_ONLY",
            "Bloklash faqat admin/owner sessiyasida mumkin. Auditor faqat tavsiya beradi.",
            EP_STAFF_ACCOUNT,
            {"session_role": identity["role"] or None},
        )

    if identity["user_id"] and target_id == identity["user_id"]:
        _audit_block(target_id, role_hint, identity, text, "SELF_BLOCK_DENIED", 403)
        return _deny(403, "SELF_BLOCK", "Sessiya egasini o'zini bloklash taqiqlangan.", EP_STAFF_ACCOUNT)

    if confirm is not True:
        _audit_block(target_id, role_hint, identity, text, "CONFIRMATION_REQUIRED", 428)
        return _as_envelope(
            envelope(
                error="CONFIRMATION_REQUIRED: `confirm=true` berilmagan",
                status_code=428,
                message=(
                    "Amal bajarilmadi: inson tasdig'i kerak. Admin `confirm=true` bilan qayta "
                    "chaqiradi; sabab va nishon ko'rsatiladi."
                ),
                endpoint=EP_STAFF_ACCOUNT,
                details={"requires_approval": True, "userId": target_id, "reason": text, "status": "pending_confirmation"},
            )
        )

    decision = check(
        SERVER_AGENT,
        "PATCH",
        EP_STAFF_ACCOUNT,
        {"reason": text},
        actor_branch=identity["branch_id"] or None,
    )
    if not decision.allowed:
        _audit_block(target_id, role_hint, identity, text, decision.rule, 403)
        return _blocked(decision, EP_STAFF_ACCOUNT)

    staff = _find_staff(target_id)
    if staff is None:
        _audit_block(target_id, role_hint, identity, text, "NOT_FOUND", 404)
        return _deny(
            404,
            "RESOURCE_NOT_FOUND",
            f"Xodim akkaunti topilmadi: {target_id}. Bloklash uchun xodim roli kerak "
            f"({', '.join(STAFF_ROLES)}); o'quvchini bu tool bloklay olmaydi.",
            EP_STAFF_ACCOUNTS,
        )

    resolved_role = role_hint or str(staff.get("role") or "").rstrip("s")
    if resolved_role not in STAFF_ROLES:
        _audit_block(target_id, resolved_role, identity, text, "ROLE_UNSUPPORTED", 400)
        return _deny(
            400,
            "ROLE_UNSUPPORTED",
            f"Xodim roli aniqlanmadi yoki qo'llab-quvvatlanmaydi: `{resolved_role or '—'}`.",
            EP_STAFF_ACCOUNTS,
        )

    if staff.get("is_active") is False:
        _audit_block(target_id, resolved_role, identity, text, "CONFLICT_ALREADY_BLOCKED", 409)
        return _as_envelope(
            envelope(
                error="CONFLICT: akkaunt allaqachon bloklangan",
                status_code=409,
                message=f"Xodim `{target_id}` allaqachon faol emas — qayta bloklash kerak emas.",
                endpoint=EP_STAFF_ACCOUNT,
                details={
                    "userId": target_id,
                    "role": resolved_role,
                    "status": "already_blocked",
                    "previous_state": {"is_active": False},
                },
            )
            | {"userId": target_id, "status": "already_blocked"}
        )

    path = EP_STAFF_ACCOUNT.replace("{role}", resolved_role).replace("{id}", target_id)
    CLIENT.fetch(path, method="PATCH", body={"isActive": False})

    # Muvaffaqiyat faqat backend holati qayta o'qib tasdiqlangandan keyin qaytariladi.
    confirmed = _find_staff(target_id) or {}
    verified = confirmed.get("is_active") is False
    if not verified:
        _audit_block(target_id, resolved_role, identity, text, "UNVERIFIED", 502)
        return _as_envelope(
            envelope(
                error="UNVERIFIED: bloklash tasdiqlanmadi",
                status_code=502,
                message=(
                    "Backend so'rovni qabul qildi, lekin akkaunt holati hali faol. "
                    "Muvaffaqiyat deb hisoblanmaydi — qayta tekshirish kerak."
                ),
                endpoint=EP_STAFF_ACCOUNT,
                details={
                    "userId": target_id,
                    "role": resolved_role,
                    "previous_state": {"is_active": staff.get("is_active")},
                    "new_state": {"is_active": confirmed.get("is_active")},
                    "verified": False,
                },
            )
            | {"userId": target_id, "status": "unverified"}
        )

    _audit_block(target_id, resolved_role, identity, text, "BLOCKED", 200)
    return _as_envelope(
        envelope(
            message=f"Xodim bloklandi: {target_id} ({resolved_role})",
            endpoint=path,
            details={
                "userId": target_id,
                "role": resolved_role,
                "previous_state": {"is_active": staff.get("is_active")},
                "new_state": {"is_active": False},
                "verified": True,
                "audit": {"local_log": str(AUDIT_LOG_PATH), "backend": "PATCH /api/branch/staff-accounts"},
                "unblock_hint": f"`PATCH /api/branch/staff-accounts/{resolved_role}/{target_id}` → `isActive: true`",
            },
        )
        | {"userId": target_id, "status": "blocked"}
    )


# ---------------------------------------------------------------------------
# Sessiya (boshqa serverlar bilan bir xil nomlash)
# ---------------------------------------------------------------------------


@mcp.tool()
@tool_guard
def audit_login(phone: str = "", password: str = "", role: str = "", force: bool = False) -> dict:
    """Audit serveri uchun sessiya ochadi (token faqat xotirada qoladi).

    Args:
        phone: Telefon (bo'sh bo'lsa `MARS_PHONE`).
        password: Parol (bo'sh bo'lsa `MARS_PASSWORD`; logga yozilmaydi).
        role: Akkaunt roli (bloklash uchun `admin`/`owner` kerak).
        force: True bo'lsa mavjud sessiya tashlanadi.
    """
    if phone:
        CLIENT.phone = phone
    if password:
        CLIENT.password = password
    if role:
        CLIENT.role = role
    if force:
        CLIENT.token = None
    summary = CLIENT.login(force=force)
    return _as_envelope(
        envelope(
            message=f"Sessiya tayyor: {summary.get('user') or summary.get('role')}",
            endpoint="/api/auth/login",
            details=summary,
        )
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
