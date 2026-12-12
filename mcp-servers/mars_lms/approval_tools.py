"""HR-S: write tools that only create pending actions for HR manager approval.

`confirm` is still accepted so an older prompt or a model that sends
`confirm=true` gets a clear answer, but it is ignored: approval exists only as an
inline Telegram button pressed by an HR manager (approval_bot.py).
No tool takes or returns a password: staff_create generates a temporary one
server-side and the bot delivers it privately after approval.
"""
from __future__ import annotations

import re
from typing import Any

from approval import ApprovalStore, generate_password

ROLES = {"auditor": "Auditor", "bm": "Filial menejeri", "tutor": "Tutor", "intern": "Intern", "mentor": "Mentor"}
GRADES = ["Senior", "Middle", "Junior", "intern"]
DOCUMENTS = {"ariza": "Xodim arizasi", "rahbar_qarori": "Rahbar qarori"}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
CONFIRM_NOTE = ("confirm=true e'tiborsiz qoldirildi: model tasdiqlay olmaydi. "
                "HR manager Telegram'dagi 'Tasdiqlash' tugmasini bosgandan keyingina yoziladi.")


def _mask_phone(phone: str) -> str:
    return phone[:6] + " *** ** " + phone[-2:] if len(phone) >= 8 else "***"


def _canonical_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("998"):
        digits = digits[3:]
    return "+998" + digits if len(digits) == 9 and digits[0] in "3789" else ""


def validate_staff(role: str, firstname: str, lastname: str, phone: str, email: str, grade: str,
                   group_ids: list[str]) -> list[str]:
    errors = []
    if role not in ROLES:
        errors.append("role: auditor, bm, tutor, intern yoki mentor")
    for label, value in (("firstname", firstname), ("lastname", lastname)):
        if not 2 <= len((value or "").strip()) <= 80:
            errors.append(f"{label}: 2-80 belgi")
    if not _canonical_phone(phone):
        errors.append("phone: +998 va 9 raqam")
    if email and not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email.strip()):
        errors.append("email: noto'g'ri format")
    if role == "mentor" and grade and grade not in GRADES:
        errors.append("grade: Senior, Middle, Junior yoki intern")
    if role in ("auditor", "mentor") and group_ids:
        errors.append(f"{ROLES.get(role, role)} ga guruh biriktirilmaydi")
    if role == "intern" and len(group_ids) > 1:
        errors.append("intern: faqat 1 ta guruh")
    if any(not ID_RE.match(g) for g in group_ids):
        errors.append("group_ids: noto'g'ri ID")
    return errors


def register_approval_tools(mcp, result, store_factory=ApprovalStore):
    if getattr(mcp, "_mars_approval_registered", False):
        return
    mcp._mars_approval_registered = True

    def pending(store: ApprovalStore, created: dict[str, Any], summary: str, confirm: bool) -> Any:
        message = "Tasdiq so'rovi HR managerga yuborildi. Hech narsa yozilmadi."
        return result({"success": True, "status": 202, "source": "approval", "message": message,
                       "data": {**created, "summary": summary, "written": False,
                                **({"note": CONFIRM_NOTE} if confirm else {})}})

    @mcp.tool()
    async def staff_create(role: str, firstname: str, lastname: str, phone: str, email: str = "",
                           grade: str = "", group_ids: str = "", employee_telegram_id: int = 0,
                           confirm: bool = False):
        """Yangi xodim uchun TASDIQ SO'ROVI yaratadi; backendga yozmaydi.
        Parol so'ralmaydi: vaqtinchalik parol serverda yaratiladi va tasdiqdan keyin
        xodimga (employee_telegram_id) yoki tasdiqlagan HR managerga shaxsiy xabarda boradi.
        `confirm` e'tiborsiz — tasdiq faqat HR manager Telegram tugmasi bilan."""
        groups = [g.strip() for g in (group_ids or "").split(",") if g.strip()]
        errors = validate_staff(role, firstname, lastname, phone, email, grade, groups)
        if errors:
            return result({"success": False, "status": 400, "source": "local",
                           "message": "Anketa to'liq emas; so'rov yaratilmadi.", "data": {"errors": errors}})
        store = store_factory()
        payload = {"role": role, "firstname": firstname.strip(), "lastname": lastname.strip(),
                   "phone": _canonical_phone(phone), "email": email.strip(), "grade": grade if role == "mentor" else "",
                   "group_ids": groups, "employee_telegram_id": int(employee_telegram_id or 0)}
        summary = (f"Yangi xodim: {payload['firstname']} {payload['lastname']} — {ROLES[role]}, "
                   f"tel {_mask_phone(payload['phone'])}" + (f", guruhlar: {len(groups)}" if groups else ""))
        created = store.create("staff_create", payload, summary, secret=generate_password())
        return pending(store, created, summary, confirm)

    @mcp.tool()
    async def staff_offboard(role: str, staff_id: str, document: str, reason: str, handover_to: str,
                             confirm: bool = False):
        """Ishdan bo'shatish (akkaunt yopiladi, guruhlardan chiqariladi) uchun TASDIQ SO'ROVI.
        Yozuv o'chirilmaydi. `confirm` e'tiborsiz."""
        errors = []
        if role not in ROLES:
            errors.append("role")
        if not ID_RE.match(staff_id or ""):
            errors.append("staff_id")
        if document not in DOCUMENTS:
            errors.append("document: ariza yoki rahbar_qarori")
        if len((reason or "").strip()) < 5:
            errors.append("reason: kamida 5 belgi")
        if not (handover_to or "").strip():
            errors.append("handover_to")
        if errors:
            return result({"success": False, "status": 400, "source": "local",
                           "message": "So'rov to'liq emas; yaratilmadi.", "data": {"errors": errors}})
        store = store_factory()
        payload = {"role": role, "staff_id": staff_id, "document": document, "reason": reason.strip(),
                   "handover_to": handover_to.strip()}
        summary = f"Ishdan bo'shatish: {ROLES[role]} {staff_id} — {DOCUMENTS[document]}; sabab: {reason.strip()[:120]}"
        return pending(store, store.create("staff_offboard", payload, summary), summary, confirm)

    @mcp.tool()
    async def staff_block(role: str, staff_id: str, reason: str, confirm: bool = False):
        """Xodim akkauntini bloklash (isActive=false) uchun TASDIQ SO'ROVI. `confirm` e'tiborsiz."""
        if role not in ROLES or not ID_RE.match(staff_id or "") or len((reason or "").strip()) < 10:
            return result({"success": False, "status": 400, "source": "local",
                           "message": "role, staff_id va kamida 10 belgilik sabab kerak; so'rov yaratilmadi."})
        store = store_factory()
        payload = {"role": role, "staff_id": staff_id, "reason": reason.strip()}
        summary = f"Bloklash: {ROLES[role]} {staff_id}; sabab: {reason.strip()[:120]}"
        return pending(store, store.create("staff_block", payload, summary), summary, confirm)

    @mcp.tool()
    async def pending_action_status(pending_action_id: str):
        """Tasdiq so'rovi holati: pending / approved / rejected / expired / executed / failed."""
        action = store_factory().get(pending_action_id)
        if action is None:
            return result({"success": False, "status": 404, "source": "approval", "message": "So'rov topilmadi"})
        keep = ("id", "action", "summary", "status", "created_at", "expires_at", "decided_at", "result")
        return result({"success": True, "status": 200, "source": "approval", "message": action["status"],
                       "data": {k: action[k] for k in keep}})
