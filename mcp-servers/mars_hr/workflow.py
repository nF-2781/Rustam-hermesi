"""HR recruitment workflow orchestration.

Chain: branch manager request -> HR Manager validation -> vacancy card ->
approval -> AI-Recruiter bilingual announcements -> TEST group check ->
Telegram publication -> HR Manager report.
"""
from __future__ import annotations

import re
from datetime import date

import announcements as ann
import vacancy as vc
from knowledge import Knowledge
from store import Store
from telegram import Publisher, TelegramConfig

COUNT = re.compile(r"(\d+)\s*(?:ta|та)\b", re.IGNORECASE)

# Publication problems that keep the vacancy publishable later (not a failure).
BLOCKING_CODES = {
    "INVALID_STATUS", "CONFIG_MISSING", "DUPLICATE_PUBLICATION",
    "PRODUCTION_CHAT_BLOCKED", "CHAT_NOT_ALLOWLISTED", "FACT_CHECK_REQUIRED",
    "ANNOUNCEMENTS_MISSING",
}


def _fail(code: str, message: str, status_code: int = 400, **extra) -> dict:
    return {"success": False, "status_code": status_code, "code": code,
            "message": message, **extra}


def parse_request(text: str, knowledge: Knowledge) -> dict:
    """Extract position, branch and headcount from a plain manager message."""
    text = (text or "").strip()
    unknown: list[str] = []
    count_match = COUNT.search(text)
    count = int(count_match.group(1)) if count_match else None
    if count is None:
        unknown.append("required_count")

    position = None
    for candidate in knowledge.positions.values():
        if candidate["title"].lower() in text.lower():
            position = candidate
            break
    if position is None:
        unknown.append("position")

    branch = None
    words = re.findall(r"[A-Za-zÀ-ÿʻ'’]+(?:ga|da|dan|ning)?", text)
    for word in words:
        found = knowledge.find_branch(word)
        if found and found["name"].lower() != "test branch":
            branch = found
            break
    if branch is None:
        unknown.append("branch")

    return {
        "raw_text": text,
        "required_count": count,
        "position": position,
        "branch": branch,
        "unknown_fields": unknown,
    }


class Workflow:
    def __init__(self, state_dir=None, knowledge: Knowledge | None = None,
                 config: TelegramConfig | None = None, transport=None):
        self.store = Store(state_dir)
        self.knowledge = knowledge or Knowledge()
        self.config = config or TelegramConfig.from_env()
        self.transport = transport

    # -- helpers ---------------------------------------------------------
    def _load(self) -> dict:
        return self.store.load()

    def _get(self, state: dict, vacancy_id: str) -> dict | None:
        return (state.get("vacancies") or {}).get(vacancy_id)

    def _publisher(self, transport=None) -> Publisher:
        return Publisher(self.config, transport or self.transport)

    def get(self, vacancy_id: str) -> dict:
        card = self._get(self._load(), vacancy_id)
        if not card:
            return _fail("VACANCY_NOT_FOUND", f"`{vacancy_id}` vakansiyasi topilmadi.", 404)
        return {"success": True, "status_code": 200, "data": card}

    def list_vacancies(self, status: str | None = None) -> dict:
        cards = list((self._load().get("vacancies") or {}).values())
        if status:
            cards = [card for card in cards if card["status"] == status]
        cards.sort(key=lambda card: card["vacancy_id"])
        return {"success": True, "status_code": 200,
                "data": {"count": len(cards), "vacancies": cards}}

    # -- step 1: manager request ----------------------------------------
    def request_vacancy(self, text: str, requester: dict, payload: dict | None = None,
                        today: date | None = None) -> dict:
        parsed = parse_request(text, self.knowledge)
        payload = dict(payload or {})
        if parsed["unknown_fields"] and not payload:
            return _fail(
                "CLARIFICATION_REQUIRED",
                "So'rovdan quyidagi maydonlar aniqlanmadi: " + ", ".join(parsed["unknown_fields"])
                + ". Iltimos, lavozim, filial va xodimlar sonini aniq yozing.",
                parsed=parsed,
            )
        body = {
            "position": payload.get("position") or ({"role_id": parsed["position"]["role_id"]}
                                                    if parsed["position"] else None),
            "branch": payload.get("branch") or ({"branch_id": parsed["branch"]["branch_id"]}
                                                if parsed["branch"] else None),
            "required_count": payload.get("required_count", parsed["required_count"]),
            "requirements": payload.get("requirements"),
            "salary_range": payload.get("salary_range"),
            "employment_type": payload.get("employment_type"),
            "experience_requirements": payload.get("experience_requirements"),
            "experience_source": payload.get("experience_source"),
            "conditions": payload.get("conditions") or [],
            "contact": payload.get("contact"),
            "requested_by": payload.get("requested_by") or (requester or {}).get("agent_id"),
        }
        if not body["position"] or not body["branch"]:
            return _fail("CLARIFICATION_REQUIRED",
                         "Lavozim yoki filial so'rovdan aniqlanmadi.", parsed=parsed)

        errors = vc.validate_request(body, self.knowledge, requester)
        if errors:
            return {"success": False, "status_code": 422, "code": "VALIDATION_FAILED",
                    "message": errors[0]["message"], "errors": errors, "parsed": parsed}

        state = self._load()
        vacancy_id = self.store.next_id(state, today)
        card = vc.build_card(body, self.knowledge, requester, vacancy_id, today)
        vc.append_history(card, "DRAFT", "mars-hr", f"So'rov: {text.strip()[:160]}")
        state.setdefault("vacancies", {})[vacancy_id] = card
        state["sequence"] = state.get("sequence", 0)
        self.store.save(state)
        return {"success": True, "status_code": 201, "code": "VACANCY_DRAFT_CREATED",
                "message": f"Vakansiya qoralamasi yaratildi: {vacancy_id}",
                "data": card, "parsed": parsed}

    # -- step 2: validation ---------------------------------------------
    def validate(self, vacancy_id: str) -> dict:
        state = self._load()
        card = self._get(state, vacancy_id)
        if not card:
            return _fail("VACANCY_NOT_FOUND", f"`{vacancy_id}` topilmadi.", 404)
        requester = {"agent_id": card["requested_by"], "role": "branch_manager",
                     "branch_id": card["requested_by_branch"]}
        payload = {
            "position": card["position"],
            "branch": card["branch"],
            "required_count": card["required_count"],
            "requirements": card["requirements"],
            "salary_range": card["salary_range"],
            "employment_type": card["employment_type"],
            "experience_requirements": card["experience_requirements"],
            "experience_source": card["experience_source"],
        }
        errors = vc.validate_request(payload, self.knowledge, requester)
        if errors:
            card["status"] = "FAILED"
            vc.append_history(card, "FAILED", "mars-hr", errors[0]["code"])
            self.store.save(state)
            return {"success": False, "status_code": 422, "code": "VALIDATION_FAILED",
                    "message": errors[0]["message"], "errors": errors, "data": card}
        if not vc.can_transition(card["status"], "PENDING_APPROVAL"):
            return _fail("INVALID_STATUS", f"`{card['status']}` holatidan tasdiqqa o'tilmaydi.", 409)
        card["status"] = "PENDING_APPROVAL"
        vc.append_history(card, "PENDING_APPROVAL", "mars-hr", "Validatsiya o'tdi")
        self.store.save(state)
        return {"success": True, "status_code": 200, "code": "PENDING_APPROVAL",
                "message": "Validatsiya o'tdi, tasdiq kutilmoqda.", "data": card}

    # -- step 3: approval ------------------------------------------------
    def approve(self, vacancy_id: str, approver: dict) -> dict:
        state = self._load()
        card = self._get(state, vacancy_id)
        if not card:
            return _fail("VACANCY_NOT_FOUND", f"`{vacancy_id}` topilmadi.", 404)
        role = (approver or {}).get("role")
        if role not in vc.APPROVER_ROLES:
            return _fail("APPROVER_UNAUTHORIZED", "Vakansiyani faqat HR Manager tasdiqlaydi.", 403)
        if card["status"] != "PENDING_APPROVAL":
            return _fail("INVALID_STATUS", f"`{card['status']}` holatdagi vakansiya tasdiqlanmaydi.", 409)
        card["status"] = "APPROVED"
        card["approved_by"] = (approver or {}).get("agent_id") or "mars-hr"
        card["approved_at"] = date.today().isoformat()
        vc.append_history(card, "APPROVED", card["approved_by"], "HR Manager tasdig'i")
        self.store.save(state)
        return {"success": True, "status_code": 200, "code": "APPROVED",
                "message": f"Vakansiya tasdiqlandi: {vacancy_id}", "data": card}

    # -- step 4: AI-Recruiter announcements ------------------------------
    def prepare_announcements(self, vacancy_id: str) -> dict:
        state = self._load()
        card = self._get(state, vacancy_id)
        if not card:
            return _fail("VACANCY_NOT_FOUND", f"`{vacancy_id}` topilmadi.", 404)
        if card["status"] != "APPROVED":
            return _fail("VACANCY_NOT_APPROVED",
                         "AI-Recruiter faqat tasdiqlangan vakansiya bilan ishlaydi.", 403)
        try:
            uz = ann.build_uz(card)
            ru = ann.build_ru(card)
            facts = ann.fact_check(card, uz, ru)
        except ann.AnnouncementError as exc:
            card["status"] = "FAILED"
            vc.append_history(card, "FAILED", "ai-recruiter", exc.code)
            self.store.save(state)
            return _fail(exc.code, exc.message, 422, data=card)
        blocked = sorted(set(ann.screen_discrimination(uz["text"] + "\n" + ru["text"])))
        if blocked:
            return _fail("DISCRIMINATION_BLOCKED",
                         "Diskriminatsion so'zlar topildi: " + ", ".join(blocked), 422)
        card["status"] = "ANNOUNCEMENT_READY"
        card["announcements"] = {"uz": uz, "ru": ru, "fact_check": facts, "version": 1,
                                 "prepared_by": "ai-recruiter",
                                 "prepared_at": date.today().isoformat()}
        vc.append_history(card, "ANNOUNCEMENT_READY", "ai-recruiter", "uz + ru e'lon tayyor")
        self.store.save(state)
        return {"success": True, "status_code": 200, "code": "ANNOUNCEMENT_READY",
                "message": "O'zbekcha va ruscha e'lon tayyor.", "data": card}

    # -- step 5: publication --------------------------------------------
    def publish(self, vacancy_id: str, chat_id: str | None = None, transport=None) -> dict:
        state = self._load()
        card = self._get(state, vacancy_id)
        if not card:
            return _fail("VACANCY_NOT_FOUND", f"`{vacancy_id}` topilmadi.", 404)
        reply = self._publisher(transport).publish(card, chat_id)
        if not reply["success"]:
            if reply.get("code") in BLOCKING_CODES:
                return reply
            card["status"] = "FAILED"
            card["last_error"] = {"code": reply.get("code"), "message": reply.get("message")}
            vc.append_history(card, "FAILED", "ai-recruiter", str(reply.get("code")))
            self.store.save(state)
            return reply
        publication = reply["publication"]
        card.setdefault("publications", []).append(publication)
        card["status"] = "PUBLISHED"
        vc.append_history(card, "PUBLISHED", "ai-recruiter",
                          f"message_id={publication['message_id']} ({publication['transport']})")
        self.store.save(state)
        return {**reply, "data": card}

    # -- step 6: HR Manager report --------------------------------------
    def report(self, vacancy_id: str) -> dict:
        reply = self.get(vacancy_id)
        if not reply["success"]:
            return reply
        card = reply["data"]
        publications = card.get("publications") or []
        latest = publications[-1] if publications else None
        salary_label = "kiritilgan" if card.get("salary_range") else "ko'rsatilmagan"
        lines = [
            "# HR Manager hisoboti",
            "",
            f"- Vakansiya: **{card['vacancy_id']}**",
            f"- Lavozim: {card['position']['title']} (`{card['position']['role_id']}`)",
            f"- Filial: {card['branch']['name']} (`{card['branch']['branch_id']}`)",
            f"- Kerakli xodimlar: {card['required_count']}",
            f"- Holat: **{card['status']}**",
            f"- Maosh: {salary_label}",
            f"- So'rovchi: {card['requested_by']} ({card['requested_by_branch']})",
            f"- Tayyorlagan: {card['created_by']}",
        ]
        if latest:
            lines += [
                f"- Telegram: {'mock (yuborilmadi)' if not latest['real_publication'] else 'yuborildi'}",
                f"- message_id: {latest['message_id']}",
                f"- chat_id: {latest['chat_id']}",
                f"- published_at: {latest['published_at']}",
            ]
        else:
            lines.append("- Telegram: yuborilmagan")
        lines += ["", "## Bosqichlar"]
        lines += [f"{index}. {step['status']} — {step['actor']} — {step['note']}"
                  for index, step in enumerate(card.get("history") or [], start=1)]
        lines += ["", "## Chegara", "- Test ma'lumoti; haqiqiy ish taklifi emas.",
                  "- Filial test fixture bo'lsa, u sinov ma'lumoti deb belgilangan."]
        return {"success": True, "status_code": 200,
                "data": {"report_markdown": "\n".join(lines), "vacancy": card,
                         "publication": latest}}

    # -- full chain ------------------------------------------------------
    def run(self, text: str, requester: dict, payload: dict | None = None,
            chat_id: str | None = None, transport=None) -> dict:
        created = self.request_vacancy(text, requester, payload)
        steps = [{"step": "request_validation", "result": created.get("code")}]
        if not created["success"]:
            return {**created, "steps": steps}
        vacancy_id = created["data"]["vacancy_id"]
        steps.append({"step": "vacancy_card", "result": vacancy_id})
        validated = self.validate(vacancy_id)
        steps.append({"step": "validation", "result": validated.get("code")})
        if not validated["success"]:
            return {**validated, "vacancy_id": vacancy_id, "steps": steps}
        approved = self.approve(vacancy_id, {"agent_id": "mars-hr", "role": "hr_manager"})
        steps.append({"step": "approval", "result": approved.get("code")})
        if not approved["success"]:
            return {**approved, "vacancy_id": vacancy_id, "steps": steps}
        prepared = self.prepare_announcements(vacancy_id)
        steps.append({"step": "announcements", "result": prepared.get("code")})
        if not prepared["success"]:
            return {**prepared, "vacancy_id": vacancy_id, "steps": steps}
        published = self.publish(vacancy_id, chat_id, transport)
        steps.append({"step": "publication", "result": published.get("code")})
        report = self.report(vacancy_id)
        return {"success": published["success"], "status_code": published["status_code"],
                "code": published.get("code"), "vacancy_id": vacancy_id,
                "message": published.get("message"),
                "publication": published.get("publication"),
                "steps": steps, "report": report.get("data"),
                "vacancy": report.get("data", {}).get("vacancy")}
