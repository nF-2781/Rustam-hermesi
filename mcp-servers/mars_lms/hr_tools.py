"""HR staff-account tools on the shared FastMCP instance.

Four tools: one read, one intake validation, two guarded writes. Nothing is
written until the caller passes `confirm=True`, and a generated password is
returned exactly once. Backend contract: `POST/PATCH /api/branch/staff-accounts`
(see docs/yb-3110/3-hr-api-context.md).
"""
import re
import secrets
import string

STAFF_ROLES = ("auditor", "bm", "tutor", "intern", "mentor")
BASE_FIELDS = ("role", "firstname", "lastname", "phone")
_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#%+="


def _text(value):
    return str(value).strip() if value is not None else ""


def _digits(value):
    return re.sub(r"\D", "", _text(value))


def _mask_phone(phone):
    digits = _digits(phone)
    if len(digits) < 5:
        return None
    return "*" * (len(digits) - 2) + digits[-2:]


def _mask_email(email):
    email = _text(email)
    local, _, domain = email.partition("@")
    if not domain:
        return None
    return f"{local[:1]}***@{domain}"


def _group_ids(groups):
    ids = []
    for group in groups or []:
        if isinstance(group, str):
            ids.append(group)
        elif isinstance(group, dict):
            value = group.get("_id") or group.get("id")
            if value:
                ids.append(str(value))
    return ids


def _row(item):
    branch = item.get("branch")
    return {
        "staff_id": item.get("_id") or item.get("id"),
        "role": item.get("role"),
        "fullname": item.get("fullname")
        or " ".join(part for part in (item.get("firstname"), item.get("lastname")) if part),
        "is_active": item.get("isActive"),
        "phone_hint": _mask_phone(item.get("phone")),
        "email_hint": _mask_email(item.get("email")),
        "group_ids": _group_ids(item.get("groups")),
        "branch_id": branch if isinstance(branch, str) else (branch or {}).get("_id"),
    }


def intake(role=None, firstname=None, lastname=None, phone=None, email=None, group_ids=None):
    """Validate an intake request. Never writes; returns the questions to ask."""
    role = _text(role).lower()
    values = {
        "role": role,
        "firstname": _text(firstname),
        "lastname": _text(lastname),
        "phone": _text(phone),
        "email": _text(email),
    }
    missing = [field for field in BASE_FIELDS if not values[field]]
    if role and role not in STAFF_ROLES:
        return {
            "success": False,
            "status_code": 400,
            "message": (
                f"'{role}' bu tool'da yaratilmaydi. Moliya xodimi (financeManager, bugalter) "
                "uchun `POST /api/finance/staff` kerak; HR akkaunti bilan alohida so'rov qiling."
            ),
            "supported_roles": list(STAFF_ROLES),
            "missing_fields": missing,
        }
    if role == "mentor" and not values["email"]:
        missing.append("email")
    if values["phone"] and len(_digits(values["phone"])) < 9:
        missing.append("phone_number_invalid")
    if missing:
        return {
            "success": True,
            "status_code": 200,
            "message": (
                "Yozilmadi: ma'lumot to'liq emas. Barcha yetishmayotgan maydonni bir marta, "
                "birgalikda so'rang. Telefon 998XXXXXXXXX formatida bo'lsin."
            ),
            "ready_to_create": False,
            "missing_fields": missing,
            "answers_needed": {
                "role": "Xodim turi: auditor, bm, tutor, intern yoki mentor",
                "firstname": "Ism",
                "lastname": "Familiya",
                "phone": "Telefon, 998XXXXXXXXX",
                "email": "Email — mentor uchun majburiy",
                "phone_number_invalid": "Telefon raqami kamida 9 raqam bo'lishi kerak",
            },
        }
    payload = {
        "role": role,
        "firstname": values["firstname"],
        "lastname": values["lastname"],
        "phone": _digits(values["phone"]),
        "email": values["email"] or None,
    }
    if group_ids:
        payload["groupIds"] = [str(group) for group in group_ids]
    return {
        "success": True,
        "status_code": 200,
        "message": "Ma'lumot to'liq. Yaratish uchun tasdiq kerak.",
        "ready_to_create": True,
        "missing_fields": [],
        "draft": {
            "method": "POST",
            "endpoint": "/api/branch/staff-accounts",
            "body_fields": [key for key in payload if payload[key] is not None],
            "role": role,
            "fullname": f"{values['firstname']} {values['lastname']}",
            "phone_hint": _mask_phone(values["phone"]),
            "email_hint": _mask_email(values["email"]),
            "group_count": len(payload.get("groupIds") or []),
        },
        "next_step": (
            "Foydalanuvchi tasdiqlasa, hr_staff_account_create ni confirm=True bilan chaqiring. "
            "Parol serverda yaratiladi va faqat bir marta qaytadi."
        ),
    }


def _password(length=14):
    while True:
        candidate = "".join(secrets.choice(_PASSWORD_ALPHABET) for _ in range(length))
        if (
            any(char.isupper() for char in candidate)
            and any(char.islower() for char in candidate)
            and any(char.isdigit() for char in candidate)
            and any(not char.isalnum() for char in candidate)
        ):
            return candidate


def register_hr_tools(mcp, api, result):
    async def read(path, query=None):
        async with api.session_lock:
            response = await api.get(path, query)
        if not response["success"]:
            return result(api.error(response.get("status"), "HR could not read staff accounts",
                                     response.get("source", "backend")))
        return result(response)

    @mcp.tool()
    async def hr_staff_accounts(role: str | None = None, only_active: bool = False):
        """Read GET /api/branch/staff-accounts after login. Returns internal staff IDs, roles and masked contacts; no passwords, no group detail."""
        response = await read("/api/branch/staff-accounts")
        if not response.isError:
            body = response.structuredContent.get("data")
            rows = body if isinstance(body, list) else (body or {}).get("staff") or []
            rows = [_row(item) for item in rows]
            if role:
                rows = [row for row in rows if row["role"] == _text(role).lower()]
            if only_active:
                rows = [row for row in rows if row["is_active"] is not False]
            counts = {}
            for row in rows:
                counts[row["role"]] = counts.get(row["role"], 0) + 1
            response = result({
                "success": True,
                "status": 200,
                "message": f"{len(rows)} xodim akkaunti",
                "source": "backend",
                "data": {"counts_by_role": counts, "staff": rows},
            })
        return response

    @mcp.tool()
    async def hr_staff_account_intake(role: str | None = None, firstname: str | None = None,
                                      lastname: str | None = None, phone: str | None = None,
                                      email: str | None = None,
                                      group_ids: list[str] | None = None):
        """Validate a new staff account before creating it. Writes nothing. Returns missing_fields; when the list is empty the payload is ready and needs confirm=True on create. Mentor requires email."""
        return result({"success": True, "status": 200, "source": "mcp",
                       "message": "Qoralama tekshirildi; hech narsa yozilmadi",
                       "data": intake(role, firstname, lastname, phone, email, group_ids)})

    @mcp.tool()
    async def hr_staff_account_create(role: str, firstname: str, lastname: str, phone: str,
                                      email: str | None = None, group_ids: list[str] | None = None,
                                      confirm: bool = False):
        """Create one staff account (POST /api/branch/staff-accounts). Needs confirm=True and complete fields. Generates the password and returns it once. Calls no group, payment or status endpoint."""
        checked = intake(role, firstname, lastname, phone, email, group_ids)
        if not checked.get("ready_to_create"):
            return result({"success": False, "status": 400, "source": "mcp",
                           "message": "Ma'lumot to'liq emas yoki rol qo'llab-quvvatlanmaydi. "
                                      "hr_staff_account_intake bilan savollarni bering.",
                           "data": checked})
        if not confirm:
            return result({"success": False, "status": 409, "source": "mcp",
                           "message": "Yozilmadi: tasdiq yo'q. Foydalanuvchi roziligidan keyin "
                                      "confirm=True bilan qayta chaqiring.",
                           "data": checked})
        payload = {
            "role": _text(role).lower(),
            "firstname": _text(firstname),
            "lastname": _text(lastname),
            "phone": _digits(phone),
        }
        if _text(email):
            payload["email"] = _text(email)
        if group_ids:
            payload["groupIds"] = [str(group) for group in group_ids]

        if payload.get("groupIds"):
            groups = await read("/api/branch/groups")
            if groups.isError:
                return groups
            body = groups.structuredContent.get("data")
            rows = body if isinstance(body, list) else (body or {}).get("groups") or []
            known = {_group_ids([row])[0] for row in rows if _group_ids([row])}
            unknown = [group for group in payload["groupIds"] if group not in known]
            if unknown:
                return result({"success": False, "status": 422, "source": "mcp",
                               "message": "Guruh ID topilmadi. Yozilmadi.",
                               "data": {"unknown_group_ids": unknown,
                                        "known_group_ids": sorted(known)}})

        password = _password()
        payload["password"] = password
        async with api.session_lock:
            response = await api.post("/api/branch/staff-accounts", payload)
        if not response["success"]:
            return result(api.error(response.get("status"),
                                    "LMS staff account creation failed: " + _text(response.get("message")),
                                    response.get("source", "backend")))
        created = response.get("data")
        if isinstance(created, dict):
            created = dict(created)
            created.pop("password", None)
            created = created.get("staff") if isinstance(created.get("staff"), dict) else created
            created = _row(created)
        return result({"success": True, "status": response.get("status", 201),
                       "source": "backend",
                       "message": "Xodim akkaunti yaratildi. Parolni bir marta bering va saqlamang.",
                       "data": {"created": created,
                                "password": password,
                                "password_shown_once": True,
                                "branch_id": (created or {}).get("branch_id") if isinstance(created, dict) else None,
                                "checklist": ["Parolni xodimga xavfsiz kanal orqali bering",
                                              "Akkauntni `hr_staff_accounts` bilan tekshiring",
                                              "Guruh biriktirilmagan bo'lsa, guruh mas'uliga ayting"]}})

    @mcp.tool()
    async def hr_staff_account_set_active(role: str, staff_id: str, is_active: bool,
                                          confirm: bool = False):
        """Deactivate or reactivate one staff account (PATCH /api/branch/staff-accounts/{role}/{id}). Needs confirm=True. The API has no delete route, so deactivation is the only removal."""
        role = _text(role).lower()
        if role not in STAFF_ROLES:
            return result({"success": False, "status": 400, "source": "mcp",
                           "message": f"Rol xato. Ruxsat etilgan: {', '.join(STAFF_ROLES)}"})
        if not _text(staff_id):
            return result({"success": False, "status": 400, "source": "mcp",
                           "message": "staff_id kerak. Uni hr_staff_accounts dan oling."})
        if not confirm:
            return result({"success": False, "status": 409, "source": "mcp",
                           "message": "Yozilmadi: tasdiq yo'q. confirm=True bilan qayta chaqiring.",
                           "data": {"role": role, "staff_id": staff_id, "is_active": is_active}})
        async with api.session_lock:
            response = await api.patch(f"/api/branch/staff-accounts/{role}/{staff_id}",
                                       {"isActive": bool(is_active)})
        if not response["success"]:
            return result(api.error(response.get("status"),
                                    "LMS staff account update failed: " + _text(response.get("message")),
                                    response.get("source", "backend")))
        return result({"success": True, "status": response.get("status", 200), "source": "backend",
                       "message": "Xodim holati yangilandi." if is_active else "Xodim o'chirildi (isActive=false).",
                       "data": {"role": role, "staff_id": staff_id, "is_active": bool(is_active)}})
