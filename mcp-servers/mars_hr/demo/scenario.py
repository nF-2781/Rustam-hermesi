"""Run the Batch 2 scenario and write evidence files.

Usage (from the repository root):
    mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/scenario.py

Two runs are recorded:
1. `real_run`  — Telegram config comes from the environment. Without a token and
   a confirmed TEST group the chain stops at CONFIG_MISSING and nothing is sent.
2. `mock_run`  — the same chain with the offline mock transport, to prove the
   TEST-group guards, publication metadata and duplicate block.
"""
from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT))

from knowledge import Knowledge  # noqa: E402
from telegram import MockTransport, TelegramConfig  # noqa: E402
from workflow import Workflow  # noqa: E402

EVIDENCE = REPO / "evidence" / "hr-recruitment-2026-12-12"
REQUEST = "Chilonzorga 2 ta mentor kerak."
REQUESTER = {"agent_id": "branch-manager-chilonzor", "role": "branch_manager",
             "branch_id": "B-TEST-CHILONZOR"}
REQUIREMENTS = {
    "requirements": [
        {"uz": "O'zbek tilini erkin bilish", "ru": "Свободное владение узбекским языком"},
        {"uz": "O'quv markazida kamida 1 yil ish tajribasi",
         "ru": "Опыт работы в учебном центре не менее 1 года"},
        {"uz": "Dars jadvaliga moslashuvchanlik", "ru": "Гибкость по учебному графику"},
    ],
    "employment_type": "full_time",
}
MOCK_CONFIG = TelegramConfig(token="mock-test-token", test_chat_id="-1001234567890",
                             allowed={"-1001234567890"}, blocked={"-1009876543210"},
                             transport="mock")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def line(role: str, name: str, text: str) -> dict:
    return {"role": role, "name": name, "at": now(), "text": text}


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    real_config = TelegramConfig.from_env()
    real_flow = Workflow(state_dir=tempfile.mkdtemp(prefix="mars-hr-real-"),
                         knowledge=Knowledge(test_mode=True), config=real_config)
    mock_flow = Workflow(state_dir=tempfile.mkdtemp(prefix="mars-hr-mock-"),
                         knowledge=Knowledge(test_mode=True), config=MOCK_CONFIG,
                         transport=MockTransport())

    dialogue = [line("branch_manager", "Chilonzor filial manageri", REQUEST)]

    # 1. HR Manager tries to create the card from the short message only.
    first = real_flow.request_vacancy(REQUEST, REQUESTER)
    if not first["success"]:
        dialogue.append(line("hr_manager", "HR Manager (mars-hr)",
                             "So'rovni tushundim: Mentor, Chilonzor filiali, 2 xodim. "
                             "Talablar berilmagan — ularni o'zim to'qimayman.\n"
                             f"Aniqlashtirish kerak: {first['message']}"))
        dialogue.append(line("branch_manager", "Chilonzor filial manageri",
                             "Talablar: o'zbek tilini erkin bilish; o'quv markazida kamida 1 yil "
                             "tajriba; dars jadvaliga moslashuvchanlik. Ish turi: to'liq kun. "
                             "Maosh ko'rsatilmaydi."))

    # 2. HR Manager creates, validates and approves the vacancy card.
    run = real_flow.run(REQUEST, REQUESTER, REQUIREMENTS)
    card = run.get("vacancy") or {}
    dialogue.append(line("hr_manager", "HR Manager (mars-hr)",
                         "Vakansiya kartasi yaratildi.\n"
                         f"Vacancy ID: {card.get('vacancy_id')}\n"
                         f"Position: {card.get('position', {}).get('title')}\n"
                         f"Branch: {card.get('branch', {}).get('name')} "
                         f"({card.get('branch', {}).get('branch_id')}, test fixture)\n"
                         f"Required count: {card.get('required_count')}\n"
                         f"Salary range: {'berilgan' if card.get('salary_range') else 'Not specified'}\n"
                         "Status: APPROVED → AI-Recruiter ga topshirildi."))
    announcements = card.get("announcements") or {}
    dialogue.append(line("ai_recruiter", "AI-Recruiter",
                         "Vakansiya asosida e'lon tayyorlandi.\n"
                         f"O'zbekcha: {announcements.get('uz', {}).get('text', '').count(chr(10)) + 1} qator\n"
                         f"Ruscha: {announcements.get('ru', {}).get('text', '').count(chr(10)) + 1} qator\n"
                         f"Faktlar mosligi: {(announcements.get('fact_check') or {}).get('consistent')} "
                         f"{((announcements.get('fact_check') or {}).get('checks') or [])}\n"
                         f"Maosh e'longa kiritildimi: "
                         f"{(announcements.get('fact_check') or {}).get('salary_included')}"))
    publication = run.get("publication")
    if run["success"] and publication:
        dialogue.append(line("ai_recruiter", "AI-Recruiter",
                             f"Telegram TEST guruhiga yuborildi: chat_id={publication['chat_id']}, "
                             f"message_id={publication['message_id']}, "
                             f"published_at={publication['published_at']}."))
    else:
        dialogue.append(line("ai_recruiter", "AI-Recruiter",
                             "TEST Telegram guruhiga yuborish BLOKLANDI.\n"
                             f"Sabab: {run.get('code')} — {run.get('message')}\n"
                             "Guruh ID yoki bot tokeni to'qilmadi. Sozlama kutilmoqda."))
    dialogue.append(line("hr_manager", "HR Manager (mars-hr)",
                         "Yakuniy holat: ANNOUNCEMENT_READY (e'lon tayyor, publication bloklangan). "
                         "Haqiqiy Telegram yuborilishi egasi TEST guruhini tasdiqlagach bajariladi."))

    # 3. Offline gate check: same chain with the mock transport.
    mock_run = mock_flow.run(REQUEST, REQUESTER, REQUIREMENTS)
    mock_card = mock_run.get("vacancy") or {}
    mock_publication = mock_run.get("publication")
    duplicate = mock_flow.publish(mock_card.get("vacancy_id", "")) if mock_run["success"] else {}

    summary = {
        "generated_at": now(),
        "test_mode": True,
        "request": REQUEST,
        "requester": REQUESTER,
        "real_telegram": {
            "configured": real_config.configured,
            "missing": real_config.missing(),
            "transport": real_config.transport,
            "code": run.get("code"),
            "message": run.get("message"),
            "published": bool(run.get("success")),
            "publication": publication,
        },
        "mock_telegram": {
            "code": mock_run.get("code"),
            "published": bool(mock_run.get("success")),
            "publication": mock_publication,
            "duplicate_attempt": duplicate.get("code"),
        },
        "vacancy": mock_card or card,
        "dialogue": dialogue,
    }
    (EVIDENCE / "conversation.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# HR recruitment — test conversation transcript", "",
          f"Generated: {summary['generated_at']}  |  Test mode: yes", "",
          "> Real run of `mcp-servers/mars_hr` workflow code. No MARS production "
          "system was called.", ""]
    for item in dialogue:
        md.append(f"**{item['name']}** (`{item['role']}`)")
        md.append("")
        md.append(item["text"])
        md.append("")
    md += ["## Telegram configuration", "",
           f"- configured: `{real_config.configured}`",
           f"- missing: `{', '.join(real_config.missing()) or 'none'}`",
           f"- result: `{run.get('code')}` — {run.get('message')}", "",
           "## Offline mock gate check", "",
           f"- result: `{mock_run.get('code')}`",
           f"- message_id: `{(mock_publication or {}).get('message_id')}`",
           f"- duplicate attempt: `{duplicate.get('code')}`", ""]
    (EVIDENCE / "conversation.md").write_text("\n".join(md), encoding="utf-8")

    if announcements:
        (EVIDENCE / "announcement-uz.txt").write_text(
            announcements["uz"]["text"], encoding="utf-8")
        (EVIDENCE / "announcement-ru.txt").write_text(
            announcements["ru"]["text"], encoding="utf-8")

    report = run.get("report") or {}
    if report:
        (EVIDENCE / "hr-manager-report.md").write_text(
            report["report_markdown"], encoding="utf-8")

    print(json.dumps({"real": run.get("code"), "mock": mock_run.get("code"),
                      "vacancy_id": (mock_card or card).get("vacancy_id"),
                      "evidence": str(EVIDENCE)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
