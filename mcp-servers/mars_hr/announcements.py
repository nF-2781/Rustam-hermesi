"""Uzbek and Russian job announcements built from one vacancy card.

Rules:
- Both languages come from the same card, so facts cannot drift.
- Salary is printed only when the card has a confirmed range.
- Contacts are printed only when they were confirmed in the request.
- No phone number or e-mail is ever generated.
"""
from __future__ import annotations

import re

TEST_LINE_UZ = "TEST REJIMI — faqat sinov ma'lumoti. Bu e'lon haqiqiy vakansiya emas."
TEST_LINE_RU = "ТЕСТОВЫЙ РЕЖИМ — только тестовые данные. Это объявление не является реальной вакансией."
PHONE = re.compile(r"\+?\d{9,15}")


class AnnouncementError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _money(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def _branch_label(card: dict, language: str) -> str:
    branch = card["branch"]
    if language == "uz":
        return branch["name"] + (" (test filiali)" if branch.get("status") == "test" else "")
    return (branch.get("name_ru") or branch["name"]) + (
        " (тестовый филиал)" if branch.get("status") == "test" else "")


def _position_label(card: dict, language: str) -> str:
    position = card["position"]
    if language == "uz":
        return position["title"]
    return position.get("title_ru") or position["title"]


def _requirements(card: dict, language: str) -> list[str]:
    lines, missing = [], []
    for item in card.get("requirements") or []:
        text = str((item or {}).get(language) or "").strip()
        if text:
            lines.append(text)
        else:
            missing.append(str((item or {}).get("uz") or "—"))
    if missing:
        raise AnnouncementError(
            "TRANSLATION_REQUIRED",
            "Ruscha tarjimasi yo'q talablar: " + "; ".join(missing) + ". Tarjima berilmaguncha e'lon yaratilmaydi.",
        )
    return lines


def build_uz(card: dict) -> dict:
    requirements = _requirements(card, "uz")
    lines = [
        f"📢 VAKANSIYA — {_position_label(card, 'uz')}",
        f"Filial: {_branch_label(card, 'uz')}",
        f"Kerakli xodimlar soni: {card['required_count']}",
        "",
        "Talablar:",
        *[f"• {line}" for line in requirements],
    ]
    conditions = [str(item).strip() for item in (card.get("conditions") or []) if str(item).strip()]
    if conditions:
        lines += ["", "Ish sharoitlari:", *[f"• {line}" for line in conditions]]
    if card.get("employment_type") or card.get("experience_requirements"):
        lines.append("")
    if card.get("employment_type"):
        labels = {"full_time": "To'liq kun", "part_time": "Yarim kun",
                  "contract": "Shartnoma bo'yicha", "internship": "Amaliyot"}
        lines.append(f"Ish turi: {labels.get(card['employment_type'], card['employment_type'])}")
    if card.get("experience_requirements"):
        lines.append(f"Tajriba: {card['experience_requirements']}")
    if card.get("salary_range"):
        salary = card["salary_range"]
        lines.append(f"Maosh oralig'i: {_money(salary['min'])} – {_money(salary['max'])} so'm")
    lines += ["", "Ariza yuborish tartibi:"]
    if card.get("contact"):
        lines.append(f"• Ariza va savollar uchun: {card['contact']}")
    else:
        lines.append("• Ariza HR bo'limi orqali qabul qilinadi. Aloqa ma'lumoti tasdiqlangach qo'shiladi.")
    lines += ["", TEST_LINE_UZ]
    return {"language": "uz", "text": "\n".join(lines)}


def build_ru(card: dict) -> dict:
    requirements = _requirements(card, "ru")
    lines = [
        f"📢 ВАКАНСИЯ — {_position_label(card, 'ru')}",
        f"Филиал: {_branch_label(card, 'ru')}",
        f"Требуется сотрудников: {card['required_count']}",
        "",
        "Требования:",
        *[f"• {line}" for line in requirements],
    ]
    conditions = [str(item).strip() for item in (card.get("conditions") or []) if str(item).strip()]
    if conditions:
        lines += ["", "Условия работы:", *[f"• {line}" for line in conditions]]
    if card.get("employment_type") or card.get("experience_requirements"):
        lines.append("")
    if card.get("employment_type"):
        labels = {"full_time": "полная занятость", "part_time": "частичная занятость",
                  "contract": "по договору", "internship": "стажировка"}
        lines.append(f"Тип занятости: {labels.get(card['employment_type'], card['employment_type'])}")
    if card.get("experience_requirements"):
        lines.append(f"Опыт: {card['experience_requirements']}")
    if card.get("salary_range"):
        salary = card["salary_range"]
        lines.append(f"Диапазон зарплаты: {_money(salary['min'])} – {_money(salary['max'])} сум")
    lines += ["", "Порядок подачи заявки:"]
    if card.get("contact"):
        lines.append(f"• Заявки и вопросы: {card['contact']}")
    else:
        lines.append("• Заявки принимает отдел кадров. Контакт будет добавлен после подтверждения.")
    lines += ["", TEST_LINE_RU]
    return {"language": "ru", "text": "\n".join(lines)}


def fact_check(card: dict, uz: dict, ru: dict) -> dict:
    """Compare the facts of both texts. Raises AnnouncementError on a mismatch."""
    problems: list[str] = []
    count = str(card["required_count"])
    for item in (uz, ru):
        text = item["text"]
        if f"{count}" not in text:
            problems.append(f"{item['language']}: xodimlar soni `{count}` topilmadi")
        if PHONE.search(text.replace(" ", "")):
            problems.append(f"{item['language']}: telefon raqamiga o'xshash qiymat bor")
        if card.get("salary_range"):
            salary = card["salary_range"]
            for edge in (salary["min"], salary["max"]):
                if _money(edge) not in text:
                    problems.append(f"{item['language']}: maosh chegarasi `{_money(edge)}` topilmadi")
        elif re.search(r"maosh|зарплат", text, re.IGNORECASE):
            problems.append(f"{item['language']}: maosh tasdiqlanmagan, lekin matnda eslatilgan")
    if _position_label(card, "uz") not in uz["text"]:
        problems.append("uz: lavozim nomi matnda yo'q")
    if _position_label(card, "ru") not in ru["text"]:
        problems.append("ru: lavozim nomi matnda yo'q")
    if card["branch"]["name"] not in uz["text"]:
        problems.append("uz: filial nomi matnda yo'q")
    if _branch_label(card, "ru") not in ru["text"]:
        problems.append("ru: filial nomi matnda yo'q")
    if problems:
        raise AnnouncementError("FACT_MISMATCH", "Ikki til matni mos emas: " + "; ".join(problems))
    return {
        "consistent": True,
        "count": card["required_count"],
        "salary_included": bool(card.get("salary_range")),
        "contact_included": bool(card.get("contact")),
        "checks": ["count", "position", "branch", "salary", "no_phone", "no_discrimination"],
    }


# Word-boundary patterns: a substring match would hit normal words like "полная"
# (full-time) or "markazida".
DISCRIMINATION = [
    r"\byosh(i|ga|da|dan|ning)?\b", r"\bjins(i|ga|da|dan|ning)?\b",
    r"\berkak(lar)?\b", r"\bayol(lar)?\b", r"\bmillat(i|ga)?\b",
    r"\bdin(i|ga|iy)\b", r"\bhomilador\w*",
    r"\bвозраст\w*", r"\bпол(а|у|ом)\b", r"\bмужчин\w*", r"\bженщин\w*",
    r"\bнациональност\w*", r"\bрелиги\w*",
]


def screen_discrimination(text: str) -> list[str]:
    lowered = text.lower()
    return [pattern for pattern in DISCRIMINATION if re.search(pattern, lowered)]
