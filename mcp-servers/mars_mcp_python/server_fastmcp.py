#!/usr/bin/env python3
"""
MARS LMS — Model Context Protocol (MCP) Server using FastMCP

Manba: https://mars-backend-six.vercel.app/api-docs.json (218 endpoint)
Talab: pip install mcp requests
Muhit o'zgaruvchilari:
  MARS_BACKEND_URL      — backend manzili (default: production)
  MARS_API_TOKEN        — JWT (ixtiyoriy, login tool ham qo'yadi)
  MARS_APPROVAL_TOKEN   — yozuv amallari uchun tasdiq kaliti (majburiy)

Qoidalar:
  - Telefon raqamlar javobda maskalanadi: +998 90 *** ** 45
  - Yozuv amallari faqat approval_token to'g'ri bo'lsa ishlaydi
"""

import json
import os
import re
import uuid
from datetime import date

import requests
from mcp.server.fastmcp import FastMCP

BACKEND_BASE_URL = os.environ.get("MARS_BACKEND_URL", "https://mars-backend-six.vercel.app").rstrip("/")
SESSION = {
    "token": os.environ.get("MARS_API_TOKEN", ""),
    "base_url": BACKEND_BASE_URL,
}

mcp = FastMCP("mars-lms")

PHONE_RE = re.compile(r"(\+?998)(\d{2})(\d{3})(\d{2})(\d{2})")


# ----------------------------------------------------------------------------
# Yordamchi funksiyalar
# ----------------------------------------------------------------------------

def _mask_pii(value):
    """Telefon raqamlarni maskalaydi (PII himoyasi)."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if isinstance(v, str) and "phone" in k.lower():
                out[k] = PHONE_RE.sub(r"\1 \2 *** ** \5", v)
            else:
                out[k] = _mask_pii(v)
        return out
    if isinstance(value, list):
        return [_mask_pii(v) for v in value]
    if isinstance(value, str):
        return PHONE_RE.sub(r"\1 \2 *** ** \5", value)
    return value


def _clean(text: str) -> str:
    try:
        return json.dumps(_mask_pii(json.loads(text)), ensure_ascii=False)
    except Exception:
        return _mask_pii(str(text))


def _api_request(method: str, path: str, params: dict = None, body: dict = None) -> str:
    if not path.startswith("/"):
        path = "/" + path
    url = f"{SESSION['base_url']}{path}"
    headers = {"Accept": "application/json", "User-Agent": "Mars-FastMCP/2.0"}
    if SESSION.get("token"):
        headers["Authorization"] = f"Bearer {SESSION['token']}"

    try:
        res = requests.request(
            method.upper(), url, params=params or None, json=body, headers=headers, timeout=20
        )
    except Exception as exc:
        return f"Ulanish xatosi: {exc}"

    if res.status_code == 401:
        return "HTTP 401: Token yo'q yoki muddati o'tgan. Avval login toolini chaqiring."
    if res.status_code >= 400:
        message = res.text
        try:
            data = res.json()
            message = data.get("message") or data.get("error") or str(data)
        except Exception:
            pass
        return f"HTTP Xatosi {res.status_code}: {_clean(message)}"
    return _clean(res.text)


def _api_get(path: str, params: dict = None) -> str:
    return _api_request("GET", path, params=params)


def _q(**kwargs) -> dict:
    params = {}
    for key, value in kwargs.items():
        if value is None or value == "" or value is False:
            continue
        params[key] = value.lower() if isinstance(value, bool) else value
    return params


def _guard(token: str) -> str:
    expected = os.environ.get("MARS_APPROVAL_TOKEN", "").strip()
    if not expected:
        return ("Rad etildi: MARS_APPROVAL_TOKEN o'rnatilmagan. "
                "Yozuv amallari bloklangan (HITL).")
    if (token or "").strip() != expected:
        return "Rad etildi: approval_token noto'g'ri yoki yo'q. CEO/CFO tasdig'i kerak."
    return ""


def _write(method: str, path: str, body: dict, token: str) -> str:
    blocked = _guard(token)
    if blocked:
        return blocked
    return _api_request(method, path, body=body)


# ----------------------------------------------------------------------------
# Auth va umumiy
# ----------------------------------------------------------------------------

@mcp.tool()
def login(phone: str, password: str, role: str = "admin") -> str:
    """MARS LMS tizimiga kirish va tokenni xotiraga saqlash."""
    url = f"{SESSION['base_url']}/api/auth/login"
    try:
        res = requests.post(url, json={"phone": phone, "password": password, "role": role}, timeout=20)
        if res.status_code >= 400:
            return f"Login xatosi [HTTP {res.status_code}]: {_clean(res.text)}"
        data = res.json()
        token = data.get("token") or (data.get("data") or {}).get("token")
        if token:
            SESSION["token"] = token
            return f"Muvaffaqiyatli kirildi! Token xotiraga saqlandi. Foydalanuvchi: {_clean(json.dumps(data.get('user', {}), ensure_ascii=False))}"
        return f"Token topilmadi: {_clean(res.text)}"
    except Exception as exc:
        return f"So'rov xatosi: {exc}"


@mcp.tool()
def auth_me() -> str:
    """Joriy tizimga kirgan foydalanuvchi ma'lumotlari."""
    return _api_get("/api/auth/me")


@mcp.tool()
def health() -> str:
    """Server va database holatini tekshirish."""
    return _api_get("/api/health")


@mcp.tool()
def api_read(path: str, query_json: str = "") -> str:
    """Ro'yxatda yo'q GET endpointni o'qish. query_json: {"month":"2026-12"} ko'rinishida."""
    params = {}
    if query_json.strip():
        try:
            params = json.loads(query_json)
        except Exception:
            return "query_json JSON emas. Masalan: {\"month\":\"2026-12\"}"
    return _api_get(path, params)


@mcp.tool()
def api_write(method: str, path: str, body_json: str = "", approval_token: str = "") -> str:
    """Ro'yxatda yo'q yozuv endpointi. method: POST/PATCH/PUT/DELETE. Tasdiq kerak."""
    body = {}
    if body_json.strip():
        try:
            body = json.loads(body_json)
        except Exception:
            return "body_json JSON emas."
    return _write(method, path, body, approval_token)


# ----------------------------------------------------------------------------
# Filial: o'qish
# ----------------------------------------------------------------------------

@mcp.tool()
def branch_me() -> str:
    """Joriy filial admini va filial ma'lumotlari."""
    return _api_get("/api/branch/me")


@mcp.tool()
def branch_overview(month: str = "") -> str:
    """Filial bo'yicha tushum, chiqim va o'quvchilar hisoboti."""
    return _api_get("/api/branch/overview", _q(month=month))


@mcp.tool()
def groups(search: str = "", has_seats: bool = False, schedule: str = "") -> str:
    """Filialdagi o'quv guruhlari (sig'im, bo'sh joy, mentor)."""
    return _api_get("/api/branch/groups", _q(search=search, hasSeats=has_seats, schedule=schedule))


@mcp.tool()
def group_detail(group_id: str) -> str:
    """Guruh tafsiloti va unga biriktirilgan o'quvchilar."""
    return _api_get(f"/api/branch/groups/{group_id}")


@mcp.tool()
def directions() -> str:
    """Ro'yxatdan o'tishda tanlanadigan yo'nalishlar."""
    return _api_get("/api/branch/directions")


@mcp.tool()
def courses() -> str:
    """Filialga tegishli faol kurslar."""
    return _api_get("/api/branch/courses")


@mcp.tool()
def students(month: str = "", search: str = "", direction: str = "") -> str:
    """Filialdagi o'quvchilar ro'yxati va to'lov holati."""
    return _api_get("/api/branch/students", _q(month=month, search=search, direction=direction))


@mcp.tool()
def student_detail(student_id: str) -> str:
    """Bitta o'quvchi va tanlangan oy to'lov holati."""
    return _api_get(f"/api/branch/students/{student_id}")


@mcp.tool()
def student_payments(student_id: str) -> str:
    """O'quvchining filialdagi to'lov tarixi."""
    return _api_get(f"/api/branch/students/{student_id}/payments")


@mcp.tool()
def payments(month: str = "") -> str:
    """Filial to'lovlari ro'yxati."""
    return _api_get("/api/branch/payments", _q(month=month))


@mcp.tool()
def payment_receipt(payment_id: str) -> str:
    """Filial to'lovi kvitansiyasi uchun ma'lumot."""
    return _api_get(f"/api/branch/payments/{payment_id}/receipt")


@mcp.tool()
def expenses(month: str = "") -> str:
    """Filial xarajatlari ro'yxati."""
    return _api_get("/api/branch/expenses", _q(month=month))


@mcp.tool()
def debtors(month: str = "", status: str = "", search: str = "") -> str:
    """Filial qarzdorlari (to'lov muddati o'tganlar)."""
    return _api_get("/api/branch/debtors", _q(month=month, status=status, search=search))


@mcp.tool()
def attendance(group_id: str = "", student_id: str = "", date_from: str = "", date_to: str = "") -> str:
    """Filial davomati: guruh, o'quvchi va sana oralig'i bo'yicha."""
    return _api_get("/api/branch/attendance", _q(groupId=group_id, studentId=student_id, **{"from": date_from, "to": date_to}))


@mcp.tool()
def mentors() -> str:
    """Filialdagi faol mentorlar ro'yxati."""
    return _api_get("/api/branch/mentors")


@mcp.tool()
def staff_accounts() -> str:
    """Filialga biriktirilgan xodim akkauntlari (auditor, bm, tutor, intern, mentor)."""
    return _api_get("/api/branch/staff-accounts")


@mcp.tool()
def parents() -> str:
    """Filial ota-onalari."""
    return _api_get("/api/branch/parents")


@mcp.tool()
def admins() -> str:
    """Filial adminlari ro'yxati."""
    return _api_get("/api/branch/admins")


@mcp.tool()
def waitlist(status: str = "", direction: str = "", search: str = "") -> str:
    """Kutish ro'yxati (kurslarga yozilish navbati)."""
    return _api_get("/api/branch/waitlist", _q(status=status, direction=direction, search=search))


@mcp.tool()
def groups_report() -> str:
    """Guruhlar bo'yicha o'quvchi va oylik qarz hisoboti."""
    return _api_get("/api/branch/reports/groups")


@mcp.tool()
def audit_logs() -> str:
    """Filialning o'quvchi, guruh, to'lov va xarajat amallari tarixi."""
    return _api_get("/api/branch/audit-logs")


@mcp.tool()
def inactive_students() -> str:
    """7+ kundan beri platformaga kirmagan o'quvchilar."""
    return _api_get("/api/branch/inactive-students")


@mcp.tool()
def transfers() -> str:
    """Filial bo'yicha guruh ko'chirishlar jurnali."""
    return _api_get("/api/branch/transfers")


@mcp.tool()
def attendance_risks() -> str:
    """Kursni tashlab ketish xavfi (3+ dars qoldirgan o'quvchilar)."""
    return _api_get("/api/branch/attendance-risks")


# ----------------------------------------------------------------------------
# Moliya: o'qish
# ----------------------------------------------------------------------------

@mcp.tool()
def finance_overview(branch: str = "", start_date: str = "", end_date: str = "") -> str:
    """Moliya umumiy holati va asosiy KPI ko'rsatkichlari."""
    return _api_get("/api/finance/overview", _q(branch=branch, startDate=start_date, endDate=end_date))


@mcp.tool()
def finance_reports_branches() -> str:
    """Filiallar kesimidagi moliya hisoboti."""
    return _api_get("/api/finance/reports/branches")


@mcp.tool()
def finance_payments(page: int = 1, limit: int = 50, search: str = "", method: str = "",
                     status: str = "", branch: str = "", start_date: str = "", end_date: str = "") -> str:
    """Barcha to'lovlar ro'yxati (filtr va sahifa bilan)."""
    return _api_get("/api/finance/payments", _q(page=page, limit=limit, search=search, method=method,
                                                status=status, branch=branch,
                                                startDate=start_date, endDate=end_date))


@mcp.tool()
def finance_payment_detail(payment_id: str) -> str:
    """Bitta to'lov tafsilotlari."""
    return _api_get(f"/api/finance/payments/{payment_id}")


@mcp.tool()
def finance_expenses(page: int = 1, limit: int = 50, category: str = "", status: str = "",
                     branch: str = "", search: str = "", start_date: str = "", end_date: str = "") -> str:
    """Ofis va filial xarajatlari ro'yxati."""
    return _api_get("/api/finance/expenses", _q(page=page, limit=limit, category=category, status=status,
                                                branch=branch, search=search,
                                                startDate=start_date, endDate=end_date))


@mcp.tool()
def finance_salaries(month: str = "", role: str = "", status: str = "", salary_type: str = "",
                     branch: str = "", page: int = 1, limit: int = 50) -> str:
    """Xodimlar maoshlari, bonus, jarima va avanslar."""
    return _api_get("/api/finance/salaries", _q(page=page, limit=limit, month=month, role=role,
                                                status=status, type=salary_type, branch=branch))


@mcp.tool()
def finance_debtors(branch: str = "", search: str = "", page: int = 1, limit: int = 50) -> str:
    """Qarzdor talabalar ro'yxati (moliya bo'limi)."""
    return _api_get("/api/finance/debtors", _q(branch=branch, search=search, page=page, limit=limit))


@mcp.tool()
def finance_staff() -> str:
    """Barcha moliya xodimlari va buxgalterlar ro'yxati."""
    return _api_get("/api/finance/staff")


@mcp.tool()
def finance_owner_summary() -> str:
    """Rahbar paneli: filiallar kesimida tushum (naqd/karta) va xarajatlar."""
    return _api_get("/api/finance/owner/summary")


@mcp.tool()
def finance_owner_monthly_fees() -> str:
    """Oylik to'lov holati: kim to'lagan, qisman to'lagan, to'lamagan."""
    return _api_get("/api/finance/owner/monthly-fees")


@mcp.tool()
def finance_owner_mentor_earnings() -> str:
    """Mentorlar daromadi (o'quvchi tasdiqlagan \"keldi\" darslar bo'yicha)."""
    return _api_get("/api/finance/owner/mentor-earnings")


# ----------------------------------------------------------------------------
# AI analytics
# ----------------------------------------------------------------------------

@mcp.tool()
def ai_finance_summary(branch_id: str = "", month: str = "", start_date: str = "", end_date: str = "") -> str:
    """Moliya tahlili: tushum, xarajat, kassa qoldig'i."""
    return _api_get("/api/ai/analytics/finance-summary",
                    _q(branchId=branch_id, month=month, startDate=start_date, endDate=end_date))


@mcp.tool()
def ai_debtors_summary(branch_id: str = "", min_debt: float = 0, page: int = 1, limit: int = 50) -> str:
    """Qarzdorlik tahlili: debitorlik qarzlari va qarzdor talabalar."""
    return _api_get("/api/ai/analytics/debtors-summary",
                    _q(branchId=branch_id, minDebt=min_debt, page=page, limit=limit))


@mcp.tool()
def ai_branch_overview(branch_id: str = "") -> str:
    """Filial umumiy tahlili: guruhlar, o'quvchilar, mentorlar."""
    return _api_get("/api/ai/analytics/branch-overview", _q(branchId=branch_id))


@mcp.tool()
def ai_attendance_summary(branch_id: str = "", start_date: str = "", end_date: str = "", group_id: str = "") -> str:
    """Davomat sog'lamligi tahlili."""
    return _api_get("/api/ai/analytics/attendance-summary",
                    _q(branchId=branch_id, startDate=start_date, endDate=end_date, groupId=group_id))


# ----------------------------------------------------------------------------
# Mentor portali: o'qish
# ----------------------------------------------------------------------------

@mcp.tool()
def mentor_me() -> str:
    """Mentor profili va kutilayotgan davomatlar."""
    return _api_get("/api/mentor/me")


@mcp.tool()
def mentor_groups() -> str:
    """Mentorga biriktirilgan faol guruhlar."""
    return _api_get("/api/mentor/groups")


@mcp.tool()
def mentor_attendance(group_id: str = "", date: str = "") -> str:
    """Tanlangan kun va guruh uchun davomat ro'yxati."""
    return _api_get("/api/mentor/attendance", _q(groupId=group_id, date=date))


@mcp.tool()
def mentor_earnings() -> str:
    """Mentorning oylik daromadi (tasdiqlangan darslar bo'yicha)."""
    return _api_get("/api/mentor/earnings")


# ----------------------------------------------------------------------------
# Yozuv amallari (approval_token talab qiladi)
# ----------------------------------------------------------------------------

# ----------------------------------------------------------------------------
# HR: anketa tekshiruvi va hisobotlar
# ----------------------------------------------------------------------------

ROLE_LABELS = {
    "auditor": "Auditor",
    "bm": "Filial menejeri",
    "tutor": "Tutor",
    "intern": "Intern",
    "mentor": "Mentor",
}
GRADE_LABELS = ["Senior", "Middle", "Junior", "intern"]


def _digits(phone: str) -> str:
    return re.sub(r"\D", "", phone or "")


@mcp.tool()
def hr_staff_validate(role: str = "", firstname: str = "", lastname: str = "", phone: str = "",
                      password: str = "", email: str = "", grade: str = "",
                      group_ids: str = "") -> str:
    """Hodim anketasini tekshiradi. Hech narsa yozmaydi.
    Yetishmagan yoki xato maydon bo'yicha savollar ro'yxatini qaytaradi.
    group_ids: vergul bilan ajratilgan guruh ID lari."""
    questions = []
    errors = []
    groups = [g.strip() for g in (group_ids or "").split(",") if g.strip()]

    if not role:
        questions.append("Hodim qaysi lavozimga qabul qilinadi? auditor / bm / tutor / intern / mentor")
    elif role not in ROLE_LABELS:
        errors.append("Lavozim faqat auditor, bm, tutor, intern yoki mentor bo'ladi.")

    if not firstname.strip():
        questions.append("Ismini yozing.")
    elif not (2 <= len(firstname.strip()) <= 80):
        errors.append("Ism 2–80 belgi bo'lishi kerak.")

    if not lastname.strip():
        questions.append("Familiyasini yozing.")
    elif not (2 <= len(lastname.strip()) <= 80):
        errors.append("Familiya 2–80 belgi bo'lishi kerak.")

    digits = _digits(phone)
    if not digits:
        questions.append("Telefon raqami? Masalan: +998 90 123 45 67")
    else:
        if digits.startswith("998"):
            digits = digits[3:]
        if len(digits) != 9:
            errors.append("Telefon +998 dan keyin 9 raqam bo'lishi kerak. Raqamni qayta yozing.")

    if not password:
        questions.append("Boshlang'ich parol? (8–128 belgi)")
    elif not (8 <= len(password) <= 128):
        errors.append("Parol 8–128 belgi bo'lishi kerak.")

    if email and not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email.strip()):
        errors.append("Email formati noto'g'ri. Masalan: ali@mars.uz")

    if role == "mentor":
        if not grade:
            questions.append("Mentor darajasi? Senior / Middle / Junior / intern (bo'sh bo'lsa Junior).")
        elif grade not in GRADE_LABELS:
            errors.append("Daraja faqat Senior, Middle, Junior yoki intern bo'ladi.")

    if role in ("auditor", "mentor") and groups:
        errors.append(f"{ROLE_LABELS[role]} ga guruh biriktirilmaydi.")
    if role == "intern" and len(groups) > 1:
        errors.append("Internga faqat 1 ta guruh biriktiriladi. Qaysi biri?")

    ok = not questions and not errors
    return json.dumps({
        "valid": ok,
        "questions": questions,
        "errors": errors,
        "canonical_phone": ("+998" + digits) if len(digits) == 9 else "",
        "note": "Anketa to'liq. Tasdiq so'rang, keyin hr_staff_create chaqiring." if ok
                else "hr_staff_create hali chaqirilmaydi.",
    }, ensure_ascii=False)


@mcp.tool()
def hr_mentor_workload(max_groups: int = 3) -> str:
    """Mentorlar yuklamasi: har mentorda nechta guruh bor va normadan oshganlar."""
    raw = _api_get("/api/branch/groups")
    try:
        data = json.loads(raw)
    except Exception:
        return raw
    rows = data.get("groups") or data.get("data") or []
    counts = {}
    for row in rows:
        mentor = row.get("mentor") or {}
        name = mentor.get("fullname") or mentor.get("firstname") or "noma'lum"
        key = str(mentor.get("_id") or name)
        item = counts.setdefault(key, {"mentor": name, "groups": 0})
        item["groups"] += 1
    out = sorted(counts.values(), key=lambda x: -x["groups"])
    for item in out:
        item["overloaded"] = item["groups"] > max_groups
    return _clean(json.dumps({"max_groups_per_mentor": max_groups, "mentors": out}, ensure_ascii=False))


@mcp.tool()
def hr_headcount_report() -> str:
    """Shtat hisoboti: rol bo'yicha xodim soni va faol/nofaol holati."""
    raw = _api_get("/api/branch/staff-accounts")
    try:
        data = json.loads(raw)
    except Exception:
        return raw
    rows = data.get("staff") or []
    report = {}
    for row in rows:
        role = row.get("role") or "boshqa"
        item = report.setdefault(role, {"total": 0, "active": 0, "inactive": 0})
        item["total"] += 1
        item["active" if row.get("isActive") else "inactive"] += 1
    return _clean(json.dumps({"total": len(rows), "by_role": report}, ensure_ascii=False))


@mcp.tool()
def staff_create(role: str, firstname: str, lastname: str, phone: str, password: str,
                 group_ids: str = "", email: str = "", grade: str = "",
                 approval_token: str = "") -> str:
    """Yangi xodim akkaunti. role: auditor|bm|tutor|intern|mentor. group_ids: vergul bilan.
    grade faqat mentor uchun: Senior|Middle|Junior|intern."""
    body = {"role": role, "firstname": firstname, "lastname": lastname,
            "phone": phone, "password": password}
    if group_ids:
        body["groupIds"] = [g.strip() for g in group_ids.split(",") if g.strip()]
    if email:
        body["email"] = email
    if grade and role == "mentor":
        body["grade"] = grade
    return _write("POST", "/api/branch/staff-accounts", body, approval_token)


@mcp.tool()
def staff_update(role: str, staff_id: str, password: str = "", is_active: bool = None,
                 group_ids: str = "", approval_token: str = "") -> str:
    """Xodim paroli, faolligi yoki guruhlarini yangilash."""
    body = {}
    if password:
        body["password"] = password
    if is_active is not None:
        body["isActive"] = is_active
    if group_ids:
        body["groupIds"] = [g.strip() for g in group_ids.split(",") if g.strip()]
    if not body:
        return "Bo'sh so'rov: password, is_active yoki group_ids bering."
    return _write("PATCH", f"/api/branch/staff-accounts/{role}/{staff_id}", body, approval_token)


@mcp.tool()
def student_create(fullname: str, direction: str, phone: str, password: str, monthly_fee: float,
                   group_id: str = "", billing_start_month: str = "", approval_token: str = "") -> str:
    """Filialga yangi o'quvchi va uning loginini yaratish."""
    body = {"fullname": fullname, "direction": direction, "phone": phone,
            "password": password, "monthlyFee": monthly_fee}
    if group_id:
        body["groupId"] = group_id
    if billing_start_month:
        body["billingStartMonth"] = billing_start_month
    return _write("POST", "/api/branch/students", body, approval_token)


@mcp.tool()
def student_update(student_id: str, fullname: str = "", monthly_fee: float = 0,
                   status: str = "", group_id: str = "", direction: str = "",
                   password: str = "", approval_token: str = "") -> str:
    """O'quvchining ismi, narxi, holati, guruhi yoki parolini yangilash."""
    body = {}
    if fullname:
        body["fullname"] = fullname
    if monthly_fee:
        body["monthlyFee"] = monthly_fee
    if status:
        body["status"] = status
    if group_id:
        body["groupId"] = group_id
    if direction:
        body["direction"] = direction
    if password:
        body["password"] = password
    if not body:
        return "Bo'sh so'rov: kamida bitta maydon bering."
    return _write("PATCH", f"/api/branch/students/{student_id}", body, approval_token)


@mcp.tool()
def branch_payment_create(student_id: str, month: str, amount: float = 0,
                          cash_amount: float = 0, card_amount: float = 0, method: str = "",
                          request_id: str = "", approval_token: str = "") -> str:
    """Qabul qilingan oylik to'lovni qayd etish. request_id bo'sh bo'lsa avtomatik beriladi."""
    body = {"studentId": student_id, "month": month,
            "requestId": request_id or str(uuid.uuid4())}
    if amount:
        body["amount"] = amount
    if cash_amount:
        body["cashAmount"] = cash_amount
    if card_amount:
        body["cardAmount"] = card_amount
    if method:
        body["method"] = method
    return _write("POST", "/api/branch/payments", body, approval_token)


@mcp.tool()
def branch_expense_create(title: str, amount: float, category: str = "", payment_method: str = "",
                          description: str = "", request_id: str = "",
                          approval_token: str = "") -> str:
    """Filial xarajatini qayd etish."""
    body = {"title": title, "amount": amount,
            "requestId": request_id or str(uuid.uuid4())}
    if category:
        body["category"] = category
    if payment_method:
        body["paymentMethod"] = payment_method
    if description:
        body["description"] = description
    return _write("POST", "/api/branch/expenses", body, approval_token)


@mcp.tool()
def group_create(name: str, mentor_id: str, course_id: str = "", direction: str = "",
                 schedule: str = "", capacity: int = 15, approval_token: str = "") -> str:
    """Yangi o'quv guruhi yaratish."""
    body = {"name": name, "mentorId": mentor_id, "capacity": capacity}
    if course_id:
        body["courseId"] = course_id
    if direction:
        body["direction"] = direction
    if schedule:
        body["schedule"] = schedule
    return _write("POST", "/api/branch/groups", body, approval_token)


@mcp.tool()
def salary_create(salary_type: str, amount: int, employee_name: str = "", role: str = "",
                  branch: str = "", month: str = "", status: str = "", description: str = "",
                  approval_token: str = "") -> str:
    """Xodimga maosh, bonus, jarima yoki avans yozish.
    salary_type: salary|bonus|penalty|advance. amount: butun son, 0 dan katta (UZS).
    status: paid|pending|rejected (bo'sh bo'lsa paid). month: YYYY-MM."""
    if salary_type not in PAYROLL_TYPES:
        return f"Xato: salary_type faqat {', '.join(PAYROLL_TYPES)} bo'ladi."
    if not isinstance(amount, int) or amount <= 0:
        return "Xato: amount butun son va 0 dan katta bo'lishi kerak."
    if status and status not in PAYROLL_STATUSES:
        return f"Xato: status faqat {', '.join(PAYROLL_STATUSES)} bo'ladi."
    if month and not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", month):
        return "Xato: month YYYY-MM formatida bo'lishi kerak. Masalan: 2026-12"
    body = {"type": salary_type, "amount": amount}
    if employee_name:
        body["employeeName"] = employee_name
    if role:
        body["role"] = role
    if branch:
        body["branch"] = branch
    if month:
        body["month"] = month
    if status:
        body["status"] = status
    if description:
        body["description"] = description
    return _write("POST", "/api/finance/salaries", body, approval_token)


# ----------------------------------------------------------------------------
# PAYROLL: maosh fondi hisoboti va tekshiruvi
# ----------------------------------------------------------------------------

PAYROLL_TYPES = ["salary", "bonus", "penalty", "advance"]
PAYROLL_STATUSES = ["paid", "pending", "rejected"]
PAYROLL_ROLES = ["intern", "mentor", "admin", "bugalter", "manager", "other"]
EARNINGS_TYPES = ["salary", "bonus", "advance"]


def _month_check(month: str) -> str:
    if not month:
        return date.today().strftime("%Y-%m")
    if not re.match(r"^\d{4}-(0[1-9]|1[0-2])$", month):
        return ""
    return month


def _salary_rows(month: str, branch: str) -> tuple:
    """Barcha sahifalardagi maosh yozuvlarini yig'adi."""
    rows = []
    page = 1
    while page <= 30:
        raw = _api_get("/api/finance/salaries", _q(page=page, limit=100, month=month, branch=branch))
        try:
            data = json.loads(raw)
        except Exception:
            return [], raw
        batch = data.get("salaries") or []
        rows.extend(batch)
        pages = int(data.get("pages") or 1)
        if page >= pages or not batch:
            break
        page += 1
    return rows, ""


def _employee_key(row: dict) -> str:
    for field in ("intern", "mentor"):
        person = row.get(field)
        if isinstance(person, dict) and person.get("_id"):
            return str(person["_id"])
    return (row.get("employeeName") or "").strip().lower()


@mcp.tool()
def payroll_month_summary(month: str = "", branch: str = "") -> str:
    """Maosh fondi svodkasi: oy bo'yicha turi, holati va lavozimi kesimida jami.
    month: YYYY-MM (bo'sh bo'lsa joriy oy). branch: filial ID."""
    month = _month_check(month)
    if not month:
        return "Xato: month YYYY-MM formatida bo'lishi kerak. Masalan: 2026-12"
    rows, error = _salary_rows(month, branch)
    if error:
        return error

    by_type = {t: {"count": 0, "total": 0} for t in PAYROLL_TYPES}
    by_status = {s: {"count": 0, "total": 0} for s in PAYROLL_STATUSES}
    by_role = {}
    active = []
    for row in rows:
        amount = int(row.get("amount") or 0)
        salary_type = row.get("type") or "other"
        status = row.get("status") or "unknown"
        role = row.get("role") or "other"

        item = by_type.setdefault(salary_type, {"count": 0, "total": 0})
        item["count"] += 1
        item["total"] += amount
        item = by_status.setdefault(status, {"count": 0, "total": 0})
        item["count"] += 1
        item["total"] += amount
        item = by_role.setdefault(role, {"count": 0, "total": 0})
        item["count"] += 1
        item["total"] += amount

        if status != "rejected":
            active.append(row)

    earnings = sum(int(r.get("amount") or 0) for r in active if r.get("type") in EARNINGS_TYPES)
    penalties = sum(int(r.get("amount") or 0) for r in active if r.get("type") == "penalty")
    paid = sum(int(r.get("amount") or 0) for r in active if r.get("status") == "paid")
    pending = sum(int(r.get("amount") or 0) for r in active if r.get("status") == "pending")

    return _clean(json.dumps({
        "month": month,
        "branch": branch or "barchasi",
        "records": len(rows),
        "by_type": by_type,
        "by_status": by_status,
        "by_role": by_role,
        "fund": {
            "earnings": earnings,
            "penalties": penalties,
            "net_fund": earnings - penalties,
            "paid": paid,
            "pending": pending,
            "left_to_pay": pending,
        },
        "currency": "UZS",
        "note": "rejected holatidagi yozuvlar fondga qo'shilmaydi.",
    }, ensure_ascii=False, indent=2))


@mcp.tool()
def payroll_check(month: str = "", branch: str = "") -> str:
    """Oylik maosh yozuvlarini tekshiradi. Xato va shubhali yozuvlar ro'yxatini qaytaradi.
    Hech narsa yozmaydi. month: YYYY-MM (bo'sh bo'lsa joriy oy)."""
    month = _month_check(month)
    if not month:
        return "Xato: month YYYY-MM formatida bo'lishi kerak. Masalan: 2026-12"
    rows, error = _salary_rows(month, branch)
    if error:
        return error

    issues = []
    seen = {}
    for row in rows:
        problems = []
        amount = int(row.get("amount") or 0)
        salary_type = row.get("type") or ""
        role = row.get("role") or "other"
        key_employee = _employee_key(row)

        if salary_type not in PAYROLL_TYPES:
            problems.append("type noto'g'ri: salary|bonus|penalty|advance bo'ladi.")
        if amount <= 0:
            problems.append("amount 0 yoki manfiy.")
        if not key_employee:
            problems.append("Xodim ko'rsatilmagan (employeeName yoki mentorId/internId kerak).")
        if role not in PAYROLL_ROLES:
            problems.append("role noto'g'ri.")
        if not row.get("branch"):
            problems.append("Filial ko'rsatilmagan.")
        if not row.get("month"):
            problems.append("Oy ko'rsatilmagan.")
        if row.get("status") == "pending":
            problems.append("To'lov hali tasdiqlanmagan (pending).")
        if salary_type == "penalty" and not (row.get("description") or "").strip():
            problems.append("Jarima sababi (description) yozilmagan.")

        dup_key = (key_employee, salary_type, row.get("month") or month)
        if key_employee and salary_type:
            if dup_key in seen:
                problems.append("Takror yozuv: shu xodim, oy va tur bo'yicha ikkinchi yozuv.")
            seen[dup_key] = row.get("_id")

        if problems:
            issues.append({
                "id": row.get("_id"),
                "employee": row.get("employeeName") or key_employee or "noma'lum",
                "type": salary_type,
                "status": row.get("status"),
                "amount": amount,
                "month": row.get("month"),
                "problems": problems,
            })

    return _clean(json.dumps({
        "month": month,
        "branch": branch or "barchasi",
        "checked": len(rows),
        "clean": not issues,
        "issues": issues,
        "note": "Muammo yo'q bo'lsa yozuvlarni tasdiqlash mumkin." if not issues
                else "Har bir yozuvni tuzatish yoki holatini payroll_set_status bilan o'zgartirish kerak.",
    }, ensure_ascii=False, indent=2))


@mcp.tool()
def payroll_set_status(salary_id: str, status: str, approval_token: str = "") -> str:
    """Maosh yozuvi holatini o'zgartirish. status: paid|pending|rejected. Tasdiq kerak (HITL)."""
    if status not in PAYROLL_STATUSES:
        return f"Xato: status faqat {', '.join(PAYROLL_STATUSES)} bo'ladi."
    if not salary_id.strip():
        return "Xato: salary_id bo'sh."
    return _write("PATCH", f"/api/finance/salaries/{salary_id}/status",
                  {"status": status}, approval_token)


if __name__ == "__main__":
    mcp.run()
