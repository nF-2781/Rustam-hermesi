"""HR offboarding: dismissal application or manager decision -> checklist -> guarded run.

TEST data only. The LMS API has no "resigned" route and no delete route
(docs/yb-3110/3-hr-api-context.md). So the record always stays: the account is
deactivated, the groups are detached, and the reason plus the hand-over note go
to a local TEST ledger (`testdata/*.test.json`). No production write happens
while the client points at the production base URL.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from hr_tools import STAFF_ROLES, _group_ids, _row, _text

DOCUMENT_TYPES = ("ariza", "rahbar_qarori")
DOCUMENT_LABELS = {
    "ariza": "Xodimning bo'shatish arizasi",
    "rahbar_qarori": "Rahbar qarori",
}
PROD_MARKERS = ("mars-backend-six.vercel.app",)
DEFAULT_LEDGER = Path(__file__).with_name("testdata") / "offboarding.test.json"
MIN_REASON_LENGTH = 5


def ledger_path():
    """Return the TEST ledger path. A file must end with `.test.json`."""
    raw = os.environ.get("MARS_OFFBOARD_LEDGER") or str(DEFAULT_LEDGER)
    path = Path(raw)
    if not path.name.endswith(".test.json"):
        raise ValueError("Ledger fayli `.test.json` bilan tugashi kerak: " + path.name)
    return path


def _load(path):
    if not path.exists():
        return {"store": "test", "note": "TEST ma'lumot; haqiqiy Mars bazasiga yozilmaydi.", "records": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("records", [])
    return data


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def is_prod_base(base_url):
    base = _text(base_url).lower()
    return any(marker in base for marker in PROD_MARKERS)


def _staff_path(role, staff_id):
    return f"/api/branch/staff-accounts/{role}/{staff_id}"


def validate(role=None, staff_id=None, document=None, reason=None, handover_to=None,
             last_working_day=None):
    """Check the offboarding request. Writes nothing, calls nothing."""
    role = _text(role).lower()
    document = _text(document).lower()
    values = {
        "role": role,
        "staff_id": _text(staff_id),
        "document": document,
        "reason": _text(reason),
        "handover_to": _text(handover_to),
        "last_working_day": _text(last_working_day),
    }
    missing = []
    wrong = {}
    if not values["role"]:
        missing.append("role")
    elif role not in STAFF_ROLES:
        wrong["role"] = f"Ruxsat etilgan rollar: {', '.join(STAFF_ROLES)}"
    if not values["staff_id"]:
        missing.append("staff_id")
    if not values["document"]:
        missing.append("document")
    elif document not in DOCUMENT_TYPES:
        wrong["document"] = "document: ariza yoki rahbar_qarori bo'lsin"
    if len(values["reason"]) < MIN_REASON_LENGTH:
        missing.append("reason")
    if not values["handover_to"]:
        missing.append("handover_to")
    if values["last_working_day"]:
        try:
            datetime.strptime(values["last_working_day"], "%Y-%m-%d")
        except ValueError:
            wrong["last_working_day"] = "Sana YYYY-MM-DD formatida bo'lsin"
    return {
        "values": values,
        "missing_fields": missing,
        "invalid_fields": wrong,
        "questions": {
            "role": "Xodim roli: auditor, bm, tutor, intern yoki mentor",
            "staff_id": "Xodim ID — hr_staff_accounts dan olinadi",
            "document": "Asos: ariza yoki rahbar_qarori",
            "reason": f"Sabab, kamida {MIN_REASON_LENGTH} belgi",
            "handover_to": "Ishni kim qabul qiladi (ism yoki staff ID)",
            "last_working_day": "Oxirgi ish kuni, YYYY-MM-DD (ixtiyoriy)",
        },
    }


def checklist(values, groups=None):
    """Six-step checklist. Two steps call the API, two are human hand-over steps."""
    role, staff_id = values["role"], values["staff_id"]
    path = _staff_path(role, staff_id)
    groups = groups or []
    return [
        {"step": 1, "key": "document", "title": DOCUMENT_LABELS.get(values["document"], values["document"]),
         "status": "bajarildi", "owner": "HR", "detail": "Asos hujjati qabul qilindi."},
        {"step": 2, "key": "account_disable", "title": "Akkauntni yopish",
         "status": "tayyor", "owner": "HR",
         "action": {"method": "PATCH", "path": path, "body": {"isActive": False}}},
        {"step": 3, "key": "groups_detach", "title": "Guruhlardan chiqarish",
         "status": "tayyor", "owner": "HR",
         "action": {"method": "PATCH", "path": path, "body": {"groupIds": []}},
         "detail": f"Hozirgi guruh soni: {len(groups)}" if groups else "Guruh ro'yxati bajarish paytida o'qiladi."},
        {"step": 4, "key": "handover", "title": "Topshirish-qabul",
         "status": "inson tasdig'i kerak", "owner": values["handover_to"],
         "detail": "Kalit, texnika, hujjat va guruh ishlari qabul qilinadi."},
        {"step": 5, "key": "final_settlement", "title": "Oxirgi hisob — C&B",
         "status": "inson tasdig'i kerak", "owner": "C&B (moliya)",
         "detail": "API'da hisob-kitob yo'li yo'q; qo'lda bajariladi. Tool pul yozmaydi."},
        {"step": 6, "key": "resigned_mark", "title": "Bazada 'bo'shagan' belgisi",
         "status": "tayyor", "owner": "HR",
         "detail": "Yozuv o'chirilmaydi. Sabab TEST jurnaliga yoziladi."},
    ]


def plan(role=None, staff_id=None, document=None, reason=None, handover_to=None,
         last_working_day=None, group_ids=None):
    checked = validate(role, staff_id, document, reason, handover_to, last_working_day)
    values = checked["values"]
    blocked = checked["missing_fields"] or checked["invalid_fields"]
    steps = checklist(values, group_ids)
    return {
        "success": not blocked,
        "status": 200 if not blocked else 400,
        "source": "mcp",
        "message": ("Reja tayyor. Yozish uchun tasdiq kerak." if not blocked
                    else "Reja to'liq emas. Barcha yetishmayotgan maydonni bir marta so'rang."),
        "ready_to_execute": not blocked,
        "missing_fields": checked["missing_fields"],
        "invalid_fields": checked["invalid_fields"],
        "answers_needed": checked["questions"],
        "draft": {
            "role": values["role"],
            "staff_id": values["staff_id"],
            "document": values["document"],
            "document_label": DOCUMENT_LABELS.get(values["document"]),
            "reason": values["reason"],
            "handover_to": values["handover_to"],
            "last_working_day": values["last_working_day"] or None,
            "record_kept": True,
        },
        "checklist": steps,
        "next_step": ("Foydalanuvchi tasdiqlasa, hr_offboard_execute ni confirm=True bilan chaqiring. "
                      "Avval apply=False quruq yurish ko'rsatadi."),
    }


async def _read_staff(api, staff_id):
    async with api.session_lock:
        response = await api.get("/api/branch/staff-accounts")
    if not response.get("success"):
        return None, response
    body = response.get("data")
    rows = body if isinstance(body, list) else (body or {}).get("staff") or []
    for item in rows:
        if str(item.get("_id") or item.get("id")) == _text(staff_id):
            return _row(item), response
    return None, response


async def execute(api, role=None, staff_id=None, document=None, reason=None, handover_to=None,
                  last_working_day=None, confirm=False, apply=False):
    checked = plan(role, staff_id, document, reason, handover_to, last_working_day)
    if not checked["ready_to_execute"]:
        return {"success": False, "status": 400, "source": "mcp",
                "message": "Reja to'liq emas. Yozilmadi.", "data": checked}
    values = checked["draft"]

    if not apply:
        return {"success": True, "status": 200, "source": "mcp",
                "message": "Quruq yurish: hech qanday so'rov yuborilmadi.",
                "data": {"dry_run": True, "checklist": checked["checklist"],
                         "network_calls": 0,
                         "note": "apply=True va confirm=True bo'lsa, 2 ta PATCH yuboriladi."}}

    if not confirm:
        return {"success": False, "status": 409, "source": "mcp",
                "message": "Yozilmadi: tasdiq yo'q. Foydalanuvchi 'ha' degandan keyin confirm=True.",
                "data": {"dry_run": True, "checklist": checked["checklist"], "network_calls": 0}}

    base = getattr(api, "base_url", "")
    if is_prod_base(base) and os.environ.get("MARS_ALLOW_PROD_WRITE") != "1":
        return {"success": False, "status": 403, "source": "mcp",
                "message": ("Bu backend TEST emas. Haqiqiy Mars bazasiga yozilmadi. "
                            "MARS_API_URL ni TEST backendga qo'ying."),
                "data": {"base_url": base, "network_calls": 0, "checklist": checked["checklist"]}}

    staff, response = await _read_staff(api, values["staff_id"])
    if staff is None:
        if response.get("success"):
            status, message = 404, "Xodim ID topilmadi."
        else:
            status, message = response.get("status") or 502, _text(response.get("message"))
        return {"success": False, "status": status, "source": response.get("source", "mcp"),
                "message": "Xodim tekshirilmadi; hech narsa yozilmadi. " + message}

    path = _staff_path(values["role"], values["staff_id"])
    done = []
    async with api.session_lock:
        first = await api.patch(path, {"isActive": False})
    if not first.get("success"):
        return {"success": False, "status": first.get("status"), "source": first.get("source", "backend"),
                "message": "Akkaunt yopilmadi. Guruhlar ham o'zgartirilmadi.", "data": {"steps_done": done}}
    done.append("account_disable")

    async with api.session_lock:
        second = await api.patch(path, {"groupIds": []})
    if second.get("success"):
        done.append("groups_detach")

    record = {
        "staff_id": values["staff_id"],
        "role": values["role"],
        "fullname": staff.get("fullname"),
        "document": values["document"],
        "reason": values["reason"],
        "handover_to": values["handover_to"],
        "last_working_day": values["last_working_day"] or None,
        "groups_before": staff.get("group_ids") or [],
        "status": "bo'shagan",
        "executed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "backend": base,
        "steps_done": done,
    }
    try:
        path_ledger = ledger_path()
        data = _load(path_ledger)
        data["records"].append(record)
        _save(path_ledger, data)
    except (OSError, ValueError) as exc:
        return {"success": False, "status": 500, "source": "mcp",
                "message": "Akkaunt yopildi, lekin TEST jurnaliga yozilmadi: " + str(exc),
                "data": {"steps_done": done, "record": record}}

    return {"success": True, "status": 200, "source": "backend",
            "message": "Xodim bo'shagan. Yozuv bazada qoldi.",
            "data": {"record": record, "steps_done": done,
                     "groups_detached": "groups_detach" in done,
                     "checklist": checked["checklist"],
                     "followups": ["C&B: oxirgi hisobni yopish",
                                   "Topshirish-qabul dalolatnomasini imzolash",
                                   "Guruhlarga yangi mentor tayinlash"]}}


def read_log(limit=20):
    try:
        path = ledger_path()
        data = _load(path)
    except (OSError, ValueError) as exc:
        return {"success": False, "status": 500, "source": "mcp", "message": str(exc)}
    records = list(reversed(data["records"]))[: max(1, int(limit))]
    counts = {}
    for item in data["records"]:
        counts[item.get("role")] = counts.get(item.get("role"), 0) + 1
    return {"success": True, "status": 200, "source": "test-ledger",
            "message": f"{len(data['records'])} ta bo'shagan yozuv (TEST)",
            "data": {"total": len(data["records"]), "counts_by_role": counts,
                     "records": records}}


def register_hr_offboarding_tools(mcp, api, result):
    @mcp.tool()
    async def hr_offboard_plan(role: str, staff_id: str, document: str, reason: str,
                               handover_to: str | None = None,
                               last_working_day: str | None = None):
        """Draft a dismissal checklist from an application (ariza) or a manager decision (rahbar_qarori). Writes nothing and calls no endpoint. Returns missing_fields and a six-step checklist: disable account, detach groups, hand-over, final settlement to C&B, 'resigned' mark with reason. The record is never deleted."""
        return result(plan(role, staff_id, document, reason, handover_to, last_working_day))

    @mcp.tool()
    async def hr_offboard_execute(role: str, staff_id: str, document: str, reason: str,
                                  handover_to: str | None = None,
                                  last_working_day: str | None = None,
                                  confirm: bool = False, apply: bool = False):
        """Run the dismissal checklist. apply=False is a dry run with zero network calls. apply=True needs confirm=True, deactivates the account, detaches all groups and writes the reason to the TEST ledger. Refuses a non-TEST backend. Never deletes the staff record."""
        reply = await execute(api, role, staff_id, document, reason, handover_to,
                              last_working_day, confirm, apply)
        return result(reply)

    @mcp.tool()
    async def hr_offboard_log(limit: int = 20):
        """Read the TEST offboarding ledger: dismissed staff IDs, roles, reasons and hand-over owners. Test data only; no backend call."""
        return result(read_log(limit))
