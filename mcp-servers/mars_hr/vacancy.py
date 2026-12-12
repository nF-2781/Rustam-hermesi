"""Vacancy card model, validation and status machine.

Every rule here comes from the Batch 2 technical task: unknown data is never
invented, salary is optional, and a production branch is never accepted.
"""
from __future__ import annotations

from datetime import date

STATUSES = [
    "DRAFT",
    "PENDING_APPROVAL",
    "APPROVED",
    "ANNOUNCEMENT_READY",
    "PUBLISHED",
    "FAILED",
    "CANCELLED",
]

TRANSITIONS = {
    "DRAFT": {"PENDING_APPROVAL", "CANCELLED", "FAILED"},
    "PENDING_APPROVAL": {"APPROVED", "CANCELLED", "FAILED"},
    "APPROVED": {"ANNOUNCEMENT_READY", "CANCELLED", "FAILED"},
    "ANNOUNCEMENT_READY": {"PUBLISHED", "CANCELLED", "FAILED"},
    "PUBLISHED": set(),
    "FAILED": {"DRAFT", "CANCELLED"},
    "CANCELLED": set(),
}

EMPLOYMENT_TYPES = {"full_time", "part_time", "contract", "internship"}
HR_ROLES = {"hr_manager", "hr_director", "mars-hr"}
APPROVER_ROLES = {"hr_manager", "hr_director"}

REQUIRED_FIELDS = [
    "vacancy_id", "position", "branch", "required_count", "requirements",
    "salary_range", "employment_type", "experience_requirements", "status",
    "created_date", "requested_by", "created_by",
]


def error(code: str, field: str, message: str) -> dict:
    return {"code": code, "field": field, "message": message}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, set())


def validate_request(payload: dict, knowledge, requester: dict) -> list[dict]:
    """Validate a raw vacancy request. Returns a list of errors (empty = valid)."""
    errors: list[dict] = []
    role = (requester or {}).get("role", "")
    requester_branch = (requester or {}).get("branch_id")

    if role not in {"branch_manager"} | HR_ROLES:
        errors.append(error("REQUESTER_UNAUTHORIZED", "requester",
                            "Faqat filial manager yoki HR Manager vakansiya so'rovi bera oladi."))

    # Position
    position = payload.get("position")
    role_id = position.get("role_id") if isinstance(position, dict) else None
    record = knowledge.position(role_id) if role_id else None
    if not role_id:
        errors.append(error("POSITION_MISSING", "position", "Lavozim ko'rsatilmagan."))
    elif record is None:
        errors.append(error("POSITION_NOT_FOUND", "position",
                            f"`{role_id}` lavozimi company positions ro'yxatida yo'q."))
    elif record.get("status") != "approved":
        errors.append(error("POSITION_NOT_APPROVED", "position",
                            "Lavozim tasdiqlanmagan; vakansiya yaratilmaydi."))

    # Branch
    branch = payload.get("branch")
    branch_id = branch.get("branch_id") if isinstance(branch, dict) else None
    branch_record = knowledge.branch(branch_id) if branch_id else None
    if not branch_id:
        errors.append(error("BRANCH_MISSING", "branch", "Filial ko'rsatilmagan."))
    elif branch_record is None:
        errors.append(error("BRANCH_NOT_FOUND", "branch",
                            f"`{branch_id}` filiali company branches ro'yxatida yo'q."))
    elif not knowledge.test_mode and branch_record.get("status") != "test":
        errors.append(error("BRANCH_OUT_OF_TEST_SCOPE", "branch",
                            "Test rejimidan tashqari filial qabul qilinmaydi."))
    elif branch_record.get("status") != "test":
        errors.append(error("PRODUCTION_BRANCH_FORBIDDEN", "branch",
                            "Production filial uchun vakansiya yaratish bloklangan."))
    elif role == "branch_manager" and requester_branch != branch_id:
        errors.append(error("ABAC_BRANCH", "branch",
                            "Filial manager faqat o'z filiali uchun so'rov bera oladi."))

    # Headcount
    count = payload.get("required_count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        errors.append(error("INVALID_COUNT", "required_count",
                            "Xodimlar soni musbat butun son bo'lishi kerak."))
    elif count > 50:
        errors.append(error("COUNT_TOO_LARGE", "required_count",
                            "Bir vakansiyada 50 dan ortiq xodim so'ralmaydi."))

    # Requirements
    requirements = payload.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        errors.append(error("REQUIREMENTS_MISSING", "requirements",
                            "Talablar ro'yxati bo'sh bo'lmasligi kerak."))
    else:
        for index, item in enumerate(requirements):
            if not isinstance(item, dict) or not str(item.get("uz") or "").strip():
                errors.append(error("REQUIREMENT_INVALID", f"requirements[{index}]",
                                    "Har talab `{uz, ru}` shaklida va o'zbekcha matn bilan bo'lishi kerak."))

    # Salary (optional)
    salary = payload.get("salary_range")
    if salary not in (None, {}):
        minimum, maximum = salary.get("min"), salary.get("max")
        for label, value in (("min", minimum), ("max", maximum)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                errors.append(error("INVALID_SALARY_RANGE", f"salary_range.{label}",
                                    "Maosh chegarasi musbat butun son bo'lishi kerak."))
                break
        else:
            if minimum > maximum:
                errors.append(error("INVALID_SALARY_RANGE", "salary_range",
                                    "Minimal maosh maksimaldan katta bo'lmasligi kerak."))
            upper = salary.get("currency", "UZS")
            if upper != "UZS":
                errors.append(error("INVALID_SALARY_CURRENCY", "salary_range.currency",
                                    "Hozir faqat UZS qabul qilinadi."))

    # Employment type (optional)
    employment = payload.get("employment_type")
    if employment not in (None, "") and employment not in EMPLOYMENT_TYPES:
        errors.append(error("INVALID_EMPLOYMENT_TYPE", "employment_type",
                            "Ish turi: full_time, part_time, contract yoki internship."))

    # Experience (optional, must not be invented)
    experience = payload.get("experience_requirements")
    if experience is not None and not isinstance(experience, str):
        errors.append(error("INVALID_EXPERIENCE", "experience_requirements",
                            "Tajriba talabi matn bo'lishi kerak."))
    if isinstance(experience, str) and experience.strip() and not payload.get("experience_source"):
        errors.append(error("EXPERIENCE_UNSOURCED", "experience_requirements",
                            "Tajriba talabi manbasi ko'rsatilmagan; tasdiqlanmagan talab e'longa kirmaydi."))
    return errors


def build_card(payload: dict, knowledge, requester: dict, vacancy_id: str,
               today: date | None = None) -> dict:
    position = knowledge.position(payload["position"]["role_id"])
    branch = knowledge.branch(payload["branch"]["branch_id"])
    salary = payload.get("salary_range") or None
    if salary:
        salary = {"min": salary["min"], "max": salary["max"], "currency": salary.get("currency", "UZS")}
    return {
        "vacancy_id": vacancy_id,
        "position": {
            "role_id": position["role_id"],
            "title": position["title"],
            "title_ru": knowledge.title_ru(position["role_id"]),
            "department": position.get("department"),
            "synthetic": position.get("synthetic", False),
        },
        "branch": {
            "branch_id": branch["branch_id"],
            "name": branch["name"],
            "name_ru": knowledge.branch_ru(branch["branch_id"]),
            "status": branch.get("status"),
            "synthetic": branch.get("synthetic", False),
        },
        "required_count": payload["required_count"],
        "requirements": payload["requirements"],
        "salary_range": salary,
        "employment_type": payload.get("employment_type") or None,
        "experience_requirements": (payload.get("experience_requirements") or None),
        "experience_source": payload.get("experience_source") or None,
        "conditions": payload.get("conditions") or [],
        "contact": payload.get("contact") or None,
        "status": "DRAFT",
        "created_date": (today or date.today()).isoformat(),
        "requested_by": payload.get("requested_by") or (requester or {}).get("agent_id"),
        "requested_by_branch": (requester or {}).get("branch_id"),
        "created_by": "mars-hr",
        "test_mode": True,
        "approved_by": None,
        "approved_at": None,
        "announcements": None,
        "publications": [],
        "history": [],
    }


def append_history(card: dict, status: str, actor: str, note: str = "") -> None:
    card.setdefault("history", []).append({
        "status": status,
        "actor": actor,
        "at": date.today().isoformat(),
        "note": note,
    })
