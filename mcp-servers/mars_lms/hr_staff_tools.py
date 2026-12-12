"""HR-T3: hodim o'qish/tekshirish/yaratish toollari (staff_*).

Manba endpointlari (mars-backend/src/router/branchAdminStaff.router.js):
  GET   /api/branch/staff-accounts
  POST  /api/branch/staff-accounts

Qoidalar:
- `staff_create` faqat `confirm=true` bilan yozadi. Tasdiqsiz hech narsa yozilmaydi.
- Telefon javobda maskalanadi (PII).
- Yozuv faqat test backendga ketadi: `MARS_API_URL` .env fayldan olinadi.
"""
from __future__ import annotations

import json
import re
from typing import Any

PHONE_RE = re.compile(r"(\+?998)(\d{2})(\d{3})(\d{2})(\d{2})")


def _mask_phone(match):
    prefix = match.group(1)
    if not prefix.startswith("+"):
        prefix = "+" + prefix
    return f"{prefix} {match.group(2)} *** ** {match.group(5)}"

ROLES = {
    "auditor": "Auditor",
    "bm": "Filial menejeri (bm)",
    "tutor": "Tutor",
    "intern": "Intern",
    "mentor": "Mentor",
}
GRADES = ["Senior", "Middle", "Junior", "intern"]


def mask(value: Any) -> Any:
    """Telefon raqamni +998 90 *** ** 45 shakliga keltiradi."""
    if isinstance(value, dict):
        return {k: mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v) for v in value]
    if isinstance(value, str):
        return PHONE_RE.sub(_mask_phone, value)
    return value


def digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


def validate_form(role: str, firstname: str, lastname: str, phone: str, password: str,
                  email: str, grade: str, group_ids: str) -> dict:
    """Lokal tekshiruv. Backend qoidalariga mos (branchAdminStaff.router.js)."""
    questions: list[str] = []
    errors: list[str] = []
    groups = [g.strip() for g in (group_ids or "").split(",") if g.strip()]

    if not role:
        questions.append("Lavozimni ayting: auditor / bm / tutor / intern / mentor?")
    elif role not in ROLES:
        errors.append("Lavozim faqat auditor, bm, tutor, intern yoki mentor bo'ladi.")

    if not (firstname or "").strip():
        questions.append("Ismni yozing.")
    elif not (2 <= len(firstname.strip()) <= 80):
        errors.append("Ism 2-80 belgi bo'lishi kerak.")

    if not (lastname or "").strip():
        questions.append("Familiyani yozing.")
    elif not (2 <= len(lastname.strip()) <= 80):
        errors.append("Familiya 2-80 belgi bo'lishi kerak.")

    num = digits(phone)
    if not num:
        questions.append("Telefon raqamini yozing. Masalan: +998 90 123 45 67")
    else:
        if num.startswith("998"):
            num = num[3:]
        if len(num) != 9:
            errors.append("Telefon +998 dan keyin 9 raqam bo'lishi kerak.")
        elif num[0] != "9" and num[0] != "8" and num[0] != "7":
            errors.append("Telefon operator kodi noto'g'ri ko'rinadi. Raqamni tekshiring.")

    if not password:
        questions.append("Boshlang'ich parol? (8-128 belgi)")
    elif not (8 <= len(password) <= 128):
        errors.append("Parol 8-128 belgi bo'lishi kerak.")

    if email and not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email.strip()):
        errors.append("Email formati noto'g'ri. Masalan: ali@mars.uz")

    if role == "mentor" and grade and grade not in GRADES:
        errors.append("Daraja faqat Senior, Middle, Junior yoki intern bo'ladi.")

    if role in ("auditor", "mentor") and groups:
        errors.append(f"{ROLES[role]} ga guruh biriktirilmaydi.")
    if role == "intern" and len(groups) > 1:
        errors.append("Internga faqat 1 ta guruh biriktiriladi.")

    return {
        "valid": not questions and not errors,
        "questions": questions,
        "errors": errors,
        "canonical_phone": ("+998" + num) if len(num) == 9 else "",
        "note": ("Anketa to'liq. Tasdiq so'rang, keyin staff_create(confirm=true) chaqiring."
                 if not questions and not errors else "staff_create hali chaqirilmaydi."),
    }


def register_hr_staff_tools(mcp, api, result):
    if getattr(mcp, "_mars_hr_staff_registered", False):
        return
    mcp._mars_hr_staff_registered = True

    async def read_staff():
        response = await api.get("/api/branch/staff-accounts")
        return response

    @mcp.tool()
    async def staff_list(role: str = "", search: str = "", limit: int = 50):
        """GET /api/branch/staff-accounts. Rol va ism bo'yicha filtr; telefon maskalanadi."""
        response = await read_staff()
        if not response["success"]:
            return result(response)
        rows = (response.get("data") or {}).get("staff") or []
        role = (role or "").strip()
        needle = (search or "").strip().lower()
        if role:
            rows = [r for r in rows if r.get("role") == role]
        if needle:
            rows = [r for r in rows if needle in str(r.get("fullname", "")).lower()
                    or needle in str(r.get("email", "")).lower()]
        limit = max(1, min(int(limit or 50), 200))
        rows = rows[:limit]
        by_role: dict[str, int] = {}
        for row in rows:
            by_role[row.get("role", "?")] = by_role.get(row.get("role", "?"), 0) + 1
        return result({"success": True, "status": 200, "source": "backend",
                       "message": f"{len(rows)} hodim", "data": mask({
                           "total": len(rows), "by_role": by_role, "staff": rows})})

    @mcp.tool()
    async def staff_detail(role: str, staff_id: str):
        """Hodim kartochkasi. Backendda GET /{role}/{id} yo'q: ro'yxatdan filtrlanadi."""
        response = await read_staff()
        if not response["success"]:
            return result(response)
        rows = (response.get("data") or {}).get("staff") or []
        found = [r for r in rows if str(r.get("_id")) == str(staff_id)]
        if role:
            found = [r for r in found if r.get("role") == role]
        if not found:
            return result({"success": False, "status": 404, "source": "backend",
                           "message": "Hodim topilmadi (filial ro'yxatida yo'q)",
                           "data": {"role": role, "staff_id": staff_id}})
        return result({"success": True, "status": 200, "source": "backend",
                       "message": "1 hodim", "data": mask(found[0])})

    @mcp.tool()
    async def staff_validate(role: str = "", firstname: str = "", lastname: str = "",
                             phone: str = "", password: str = "", email: str = "",
                             grade: str = "", group_ids: str = ""):
        """Anketani tekshiradi, hech narsa yozmaydi. Yetishmagan maydon bo'yicha savol qaytaradi."""
        return result({"success": True, "status": 200, "source": "local",
                       "message": "tekshiruv", "data": validate_form(
                           role, firstname, lastname, phone, password, email, grade, group_ids)})

    @mcp.tool()
    async def staff_create(role: str, firstname: str, lastname: str, phone: str,
                           password: str, group_ids: str = "", email: str = "",
                           grade: str = "", confirm: bool = False):
        """Yangi hodim (faqat test backend). `confirm=true` bo'lmasa hech narsa yozilmaydi."""
        check = validate_form(role, firstname, lastname, phone, password, email, grade, group_ids)
        if not check["valid"]:
            return result({"success": False, "status": 400, "source": "local",
                           "message": "Anketa to'liq emas; yozuv yaratilmadi.",
                           "data": check})
        if not confirm:
            return result({"success": False, "status": 428, "source": "mcp",
                           "message": "Tasdiq kerak: confirm=true. Hech narsa yozilmadi.",
                           "data": {"would_create": mask({
                               "role": role, "firstname": firstname, "lastname": lastname,
                               "phone": check["canonical_phone"]})}})
        body = {"role": role, "firstname": firstname, "lastname": lastname,
                "phone": check["canonical_phone"], "password": password}
        groups = [g.strip() for g in (group_ids or "").split(",") if g.strip()]
        if groups:
            body["groupIds"] = groups
        if email:
            body["email"] = email
        if grade and role == "mentor":
            body["grade"] = grade
        async with api.session_lock:
            response = await api.post("/api/branch/staff-accounts", body)
        if not response["success"]:
            return result(response)
        created = (response.get("data") or {}).get("staff") or {}
        return result({"success": True, "status": response["status"], "source": "backend",
                       "message": "Hodim yaratildi (test backend)", "data": mask(created)})

    @mcp.tool()
    async def positions_list():
        """Lavozimlar ro'yxati. Manba: backend role enum (branchAdminStaff.router.js)."""
        items = [{"role": key, "label": label, "groups": key in ("bm", "tutor", "intern"),
                  "grades": GRADES if key == "mentor" else []} for key, label in ROLES.items()]
        return result({"success": True, "status": 200, "source": "backend",
                       "message": f"{len(items)} lavozim",
                       "data": {"positions": items,
                                "note": ("Manba: POST /api/branch/staff-accounts role enum. "
                                         "Backendda 11 bandli HR tuzilmasi yo'q; "
                                         "faqat shu 5 rol qabul qilinadi.")}})
