"""MARS HR MCP server (stdio) — vacancy creation and recruitment workflow.

Local, test-only workflow service. It does not connect to the MARS backend or
any production database. Telegram publication is limited to one confirmed TEST
group; without that configuration the tools return CONFIG_MISSING and never
send anything.
"""
from __future__ import annotations

import functools
import logging
import os
import sys

from mcp.server.fastmcp import FastMCP

import knowledge as kb
from workflow import Workflow

logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("mars_hr.server")

TEST_MODE = (os.environ.get("MARS_HR_TEST_MODE") or "1").strip().lower() not in {"0", "false", "no"}

mcp = FastMCP(
    "mars-hr",
    instructions=(
        "MARS HR test-only recruitment tools. Chain: hr_vacancy_request -> hr_vacancy_validate -> "
        "hr_vacancy_approve -> hr_recruiter_announcements -> hr_telegram_publish -> hr_vacancy_report. "
        "Salary and contacts are never invented. Telegram sends only to the confirmed TEST group."
    ),
)


def _workflow() -> Workflow:
    return Workflow(knowledge=kb.Knowledge(test_mode=TEST_MODE))


def _guard(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - the agent needs a clear envelope
            logger.exception("tool xatosi: %s", func.__name__)
            return {"success": False, "status_code": 500, "code": "INTERNAL_ERROR",
                    "message": f"{type(exc).__name__}: {exc}"}
    return wrapper


@mcp.tool()
def hr_vacancy_request(vacancy_request: str,
                       requester_agent_id: str = "branch-manager",
                       requester_role: str = "branch_manager",
                       requester_branch: str | None = None,
                       payload: dict | None = None) -> dict:
    """Filial manager so'rovidan vakansiya qoralamasini yaratadi.

    Args:
        vacancy_request: Manager xabari, masalan "Chilonzorga 2 ta mentor kerak."
        requester_agent_id: So'rov yuborgan agent.
        requester_role: branch_manager yoki hr_manager.
        requester_branch: So'rovchi filiali (branch_manager uchun majburiy).
        payload: Ixtiyoriy aniqlashtirilgan maydonlar (requirements, salary_range, contact va h.k.).
    """
    requester = {"agent_id": requester_agent_id, "role": requester_role,
                 "branch_id": requester_branch}
    return _guard(_workflow().request_vacancy)(vacancy_request, requester, payload)


@mcp.tool()
def hr_vacancy_validate(vacancy_id: str) -> dict:
    """Vakansiya kartasini company knowledge bo'yicha tekshiradi va tasdiqqa yuboradi."""
    return _guard(_workflow().validate)(vacancy_id)


@mcp.tool()
def hr_vacancy_approve(vacancy_id: str, approver_agent_id: str = "mars-hr",
                       approver_role: str = "hr_manager") -> dict:
    """HR Manager vakansiyani tasdiqlaydi (faqat hr_manager/hr_director)."""
    return _guard(_workflow().approve)(vacancy_id, {"agent_id": approver_agent_id,
                                                    "role": approver_role})


@mcp.tool()
def hr_recruiter_announcements(vacancy_id: str) -> dict:
    """AI-Recruiter o'zbekcha va ruscha e'lonni tayyorlaydi va faktlarni solishtiradi."""
    return _guard(_workflow().prepare_announcements)(vacancy_id)


@mcp.tool()
def hr_telegram_publish(vacancy_id: str, chat_id: str | None = None) -> dict:
    """E'lonni faqat tasdiqlangan TEST Telegram guruhiga yuboradi.

    Guruh ID berilmasa `MARS_TG_TEST_CHAT_ID` ishlatiladi. Ruxsat ro'yxatida
    bo'lmagan yoki nomida TEST belgisi bo'lmagan guruh bloklanadi.
    """
    return _guard(_workflow().publish)(vacancy_id, chat_id)


@mcp.tool()
def hr_vacancy_get(vacancy_id: str) -> dict:
    """Bitta vakansiya kartasi va uning bosqich tarixini qaytaradi."""
    return _guard(_workflow().get)(vacancy_id)


@mcp.tool()
def hr_vacancy_list(status: str | None = None) -> dict:
    """Vakansiyalar ro'yxati; `status` bo'yicha filtr mumkin."""
    return _guard(_workflow().list_vacancies)(status)


@mcp.tool()
def hr_vacancy_report(vacancy_id: str) -> dict:
    """HR Manager uchun yakuniy hisobot (bosqichlar, e'lon, publication)."""
    return _guard(_workflow().report)(vacancy_id)


@mcp.tool()
def hr_recruitment_run(vacancy_request: str,
                       requester_branch: str | None = None,
                       requester_agent_id: str = "branch-manager",
                       payload: dict | None = None,
                       chat_id: str | None = None) -> dict:
    """Butun zanjirni bajaradi: so'rov -> karta -> tasdiq -> e'lon -> TEST guruh -> hisobot.

    Telegram konfiguratsiyasi yo'q bo'lsa zanjir CONFIG_MISSING bilan to'xtaydi va
    hech narsa yuborilmaydi.
    """
    requester = {"agent_id": requester_agent_id, "role": "branch_manager",
                 "branch_id": requester_branch}
    return _guard(_workflow().run)(vacancy_request, requester, payload, chat_id)


if __name__ == "__main__":
    logger.info("MARS HR MCP server ishga tushdi (stdio, test_mode=%s)", TEST_MODE)
    mcp.run()
