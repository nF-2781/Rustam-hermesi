"""Offline tests for the Batch 2 vacancy and recruitment workflow.

Covers the 16 cases of the technical task. No network access, no backend calls,
no real Telegram traffic.
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import announcements as ann
import vacancy as vc
from knowledge import Knowledge
from telegram import MockTransport, Publisher, TelegramConfig
from workflow import Workflow, parse_request

REQUEST = "Chilonzorga 2 ta mentor kerak."
BRANCH = "B-TEST-CHILONZOR"
TEST_CHAT = "-1001234567890"
PROD_CHAT = "-1009876543210"
REQUESTER = {"agent_id": "branch-manager-chilonzor", "role": "branch_manager", "branch_id": BRANCH}
PAYLOAD = {
    "requirements": [
        {"uz": "O'zbek tilini erkin bilish", "ru": "Свободное владение узбекским языком"},
        {"uz": "O'quv markazida ish tajribasi", "ru": "Опыт работы в учебном центре"},
    ],
}


def config(token="test-token", chat=TEST_CHAT) -> TelegramConfig:
    return TelegramConfig(token=token, test_chat_id=chat, allowed={TEST_CHAT},
                         blocked={PROD_CHAT}, transport="mock")


def workflow(directory, transport=None, cfg=None) -> Workflow:
    return Workflow(state_dir=directory, knowledge=Knowledge(test_mode=True),
                    config=cfg or config(), transport=transport or MockTransport())


def ready_workflow(directory, transport=None, cfg=None):
    """Workflow with one approved vacancy whose announcements are ready."""
    flow = workflow(directory, transport, cfg)
    card = flow.request_vacancy(REQUEST, REQUESTER, PAYLOAD)["data"]
    flow.validate(card["vacancy_id"])
    flow.approve(card["vacancy_id"], {"agent_id": "mars-hr", "role": "hr_manager"})
    flow.prepare_announcements(card["vacancy_id"])
    return flow, card["vacancy_id"]


class VacancyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.flow = workflow(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_01_manager_request_creates_draft(self):
        reply = self.flow.request_vacancy(REQUEST, REQUESTER, PAYLOAD)
        self.assertTrue(reply["success"], reply)
        card = reply["data"]
        self.assertEqual(card["status"], "DRAFT")
        self.assertEqual(card["required_count"], 2)
        self.assertEqual(card["position"]["role_id"], "mentor")
        self.assertEqual(card["branch"]["branch_id"], BRANCH)
        self.assertTrue(card["test_mode"])

    def test_02_hr_manager_accepts_request(self):
        card = self.flow.request_vacancy(REQUEST, REQUESTER, PAYLOAD)["data"]
        reply = self.flow.validate(card["vacancy_id"])
        self.assertTrue(reply["success"], reply)
        self.assertEqual(reply["data"]["status"], "PENDING_APPROVAL")
        approved = self.flow.approve(card["vacancy_id"], {"agent_id": "mars-hr", "role": "hr_manager"})
        self.assertTrue(approved["success"], approved)
        self.assertEqual(approved["data"]["status"], "APPROVED")

    def test_03_vacancy_card_has_all_required_fields(self):
        card = self.flow.request_vacancy(REQUEST, REQUESTER, PAYLOAD)["data"]
        for field in vc.REQUIRED_FIELDS:
            self.assertIn(field, card, field)
        self.assertRegex(card["vacancy_id"], r"^VAC-TEST-\d{8}-\d{4}$")
        self.assertEqual(card["created_by"], "mars-hr")
        self.assertEqual(card["requested_by"], "branch-manager-chilonzor")
        self.assertEqual(card["experience_requirements"], None)
        self.assertEqual(card["salary_range"], None)

    def test_04_invalid_position_is_rejected(self):
        bad = dict(PAYLOAD, position={"role_id": "astronaut"})
        reply = self.flow.request_vacancy(REQUEST, REQUESTER, bad)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["errors"][0]["code"], "POSITION_NOT_FOUND")
        self.assertEqual(self.flow.list_vacancies()["data"]["count"], 0)

    def test_05_missing_branch_is_rejected(self):
        bad = dict(PAYLOAD, branch={"branch_id": "B-NOT-EXIST"})
        reply = self.flow.request_vacancy("2 ta mentor kerak", REQUESTER, bad)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["errors"][0]["code"], "BRANCH_NOT_FOUND")

    def test_06_invalid_headcount_is_rejected(self):
        for value in (0, -2, True, "2", 2.5):
            reply = self.flow.request_vacancy(REQUEST, REQUESTER, dict(PAYLOAD, required_count=value))
            self.assertFalse(reply["success"], value)
            codes = {item["code"] for item in reply["errors"]}
            self.assertIn("INVALID_COUNT", codes, value)

    def test_07_no_salary_means_no_salary_in_announcement(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        texts = flow.get(vacancy_id)["data"]["announcements"]
        self.assertIsNone(flow.get(vacancy_id)["data"]["salary_range"])
        self.assertNotIn("so'm", texts["uz"]["text"])
        self.assertNotIn("сум", texts["ru"]["text"])
        self.assertFalse(texts["fact_check"]["salary_included"])

    def test_08_uzbek_announcement_sections(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        text = flow.get(vacancy_id)["data"]["announcements"]["uz"]["text"]
        for part in ("VAKANSIYA — Mentor", "Filial: Chilonzor", "Kerakli xodimlar soni: 2",
                     "Talablar:", "Ariza yuborish tartibi:", ann.TEST_LINE_UZ):
            self.assertIn(part, text)

    def test_09_russian_announcement_sections(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        text = flow.get(vacancy_id)["data"]["announcements"]["ru"]["text"]
        for part in ("ВАКАНСИЯ — Ментор", "Филиал: Чилонзор", "Требуется сотрудников: 2",
                     "Требования:", "Порядок подачи заявки:", ann.TEST_LINE_RU):
            self.assertIn(part, text)

    def test_10_language_facts_must_match(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        card = flow.get(vacancy_id)["data"]
        self.assertTrue(card["announcements"]["fact_check"]["consistent"])
        uz, ru = card["announcements"]["uz"], card["announcements"]["ru"]
        broken = {"language": "ru", "text": ru["text"].replace("2", "3")}
        with self.assertRaises(ann.AnnouncementError) as raised:
            ann.fact_check(card, uz, broken)
        self.assertEqual(raised.exception.code, "FACT_MISMATCH")
        no_ru = dict(card, requirements=[{"uz": "Yangi talab"}])
        with self.assertRaises(ann.AnnouncementError) as raised:
            ann.build_ru(no_ru)
        self.assertEqual(raised.exception.code, "TRANSLATION_REQUIRED")

    def test_11_unapproved_vacancy_is_not_published(self):
        card = self.flow.request_vacancy(REQUEST, REQUESTER, PAYLOAD)["data"]
        self.flow.validate(card["vacancy_id"])
        self.flow.approve(card["vacancy_id"], {"agent_id": "mars-hr", "role": "hr_manager"})
        reply = self.flow.publish(card["vacancy_id"], TEST_CHAT)
        self.assertEqual(reply["code"], "INVALID_STATUS")
        self.assertEqual(self.flow.get(card["vacancy_id"])["data"]["status"], "APPROVED")
        prepare = self.flow.prepare_announcements(card["vacancy_id"])
        self.assertTrue(prepare["success"])
        self.assertEqual(self.flow.get(card["vacancy_id"])["data"]["status"], "ANNOUNCEMENT_READY")

    def test_12_production_group_is_blocked(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        blocked = flow.publish(vacancy_id, PROD_CHAT)
        self.assertFalse(blocked["success"])
        self.assertEqual(blocked["code"], "PRODUCTION_CHAT_BLOCKED")
        unknown = flow.publish(vacancy_id, "-100555")
        self.assertEqual(unknown["code"], "CHAT_NOT_ALLOWLISTED")
        fake = MockTransport(title="MARS main channel")
        flow2, vacancy2 = ready_workflow(tempfile.mkdtemp(), transport=fake)
        reply = flow2.publish(vacancy2)
        self.assertEqual(reply["code"], "PRODUCTION_CHAT_BLOCKED")
        self.assertNotIn("sendMessage", [call["method"] for call in fake.calls])
        self.assertEqual(flow.get(vacancy_id)["data"]["publications"], [])

    def test_13_test_group_publication_records_metadata(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        reply = flow.publish(vacancy_id)
        self.assertTrue(reply["success"], reply)
        publication = reply["publication"]
        self.assertEqual(publication["chat_id"], TEST_CHAT)
        self.assertEqual(publication["transport"], "mock")
        self.assertFalse(publication["real_publication"])
        self.assertIsNotNone(publication["message_id"])
        self.assertTrue(publication["published_at"])
        card = flow.get(vacancy_id)["data"]
        self.assertEqual(card["status"], "PUBLISHED")
        self.assertEqual(len(card["publications"]), 1)
        self.assertEqual(card["history"][-1]["status"], "PUBLISHED")

    def test_14_telegram_errors_are_mapped(self):
        cases = {
            403: "BOT_PERMISSION_DENIED",
            401: "BOT_TOKEN_INVALID",
            400: "INVALID_GROUP_ID",
            429: "RATE_LIMITED",
            500: "TELEGRAM_API_ERROR",
        }
        for status, code in cases.items():
            flow, vacancy_id = ready_workflow(
                tempfile.mkdtemp(), transport=MockTransport(fail_with={"sendMessage": status}))
            reply = flow.publish(vacancy_id)
            self.assertEqual(reply["code"], code, status)
            self.assertEqual(flow.get(vacancy_id)["data"]["status"], "FAILED")
        flow, vacancy_id = ready_workflow(
            tempfile.mkdtemp(), transport=MockTransport(fail_with={"getChat": 0}))
        self.assertEqual(flow.publish(vacancy_id)["code"], "NETWORK_TIMEOUT")
        missing = ready_workflow(tempfile.mkdtemp(), cfg=config(token=None))
        self.assertEqual(missing[0].publish(missing[1])["code"], "CONFIG_MISSING")
        self.assertEqual(missing[0].get(missing[1])["data"]["status"], "ANNOUNCEMENT_READY")

    def test_15_duplicate_publication_is_blocked(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        self.assertTrue(flow.publish(vacancy_id)["success"])
        again = flow.publish(vacancy_id)
        self.assertFalse(again["success"])
        self.assertEqual(again["code"], "DUPLICATE_PUBLICATION")
        self.assertEqual(len(flow.get(vacancy_id)["data"]["publications"]), 1)

    def test_16_hr_manager_receives_final_report(self):
        flow, vacancy_id = ready_workflow(tempfile.mkdtemp())
        flow.publish(vacancy_id)
        report = flow.report(vacancy_id)["data"]
        text = report["report_markdown"]
        for part in ("HR Manager hisoboti", vacancy_id, "Mentor", "Chilonzor",
                     "Kerakli xodimlar: 2", "ANNOUNCEMENT_READY", "PUBLISHED"):
            self.assertIn(part, text)
        self.assertEqual(report["publication"]["chat_id"], TEST_CHAT)
        self.assertEqual([step["status"] for step in report["vacancy"]["history"]],
                         ["DRAFT", "PENDING_APPROVAL", "APPROVED",
                          "ANNOUNCEMENT_READY", "PUBLISHED"])


class GuardTests(unittest.TestCase):
    def test_branch_manager_cannot_request_other_branch(self):
        flow = workflow(tempfile.mkdtemp())
        other = dict(REQUESTER, branch_id="B-OTHER")
        reply = flow.request_vacancy(REQUEST, other, PAYLOAD)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["errors"][0]["code"], "ABAC_BRANCH")

    def test_requester_role_is_checked(self):
        flow = workflow(tempfile.mkdtemp())
        reply = flow.request_vacancy(REQUEST, dict(REQUESTER, role="student"), PAYLOAD)
        self.assertEqual({item["code"] for item in reply["errors"]}, {"REQUESTER_UNAUTHORIZED"})

    def test_salary_range_is_validated(self):
        flow = workflow(tempfile.mkdtemp())
        reply = flow.request_vacancy(REQUEST, REQUESTER,
                                     dict(PAYLOAD, salary_range={"min": 5000000, "max": 3000000}))
        self.assertIn("INVALID_SALARY_RANGE", {item["code"] for item in reply["errors"]})
        ok = flow.request_vacancy(REQUEST, REQUESTER,
                                  dict(PAYLOAD, salary_range={"min": 4000000, "max": 6000000}))
        self.assertTrue(ok["success"])
        text = ok["data"]["announcements"] if ok["data"].get("announcements") else None
        self.assertIsNone(text)
        card = ok["data"]
        self.assertEqual(card["salary_range"]["max"], 6000000)

    def test_missing_request_fields_ask_for_clarification(self):
        flow = workflow(tempfile.mkdtemp())
        parsed = parse_request("Yordam kerak", flow.knowledge)
        self.assertEqual(set(parsed["unknown_fields"]), {"required_count", "position", "branch"})
        reply = flow.request_vacancy("Yordam kerak", REQUESTER)
        self.assertEqual(reply["code"], "CLARIFICATION_REQUIRED")

    def test_experience_requires_a_source(self):
        flow = workflow(tempfile.mkdtemp())
        reply = flow.request_vacancy(REQUEST, REQUESTER,
                                     dict(PAYLOAD, experience_requirements="2 yil"))
        self.assertIn("EXPERIENCE_UNSOURCED", {item["code"] for item in reply["errors"]})

    def test_run_stops_without_telegram_config(self):
        flow = workflow(tempfile.mkdtemp(), cfg=config(token=None))
        reply = flow.run(REQUEST, REQUESTER, PAYLOAD)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["code"], "CONFIG_MISSING")
        self.assertEqual(reply["vacancy"]["status"], "ANNOUNCEMENT_READY")


if __name__ == "__main__":
    unittest.main(verbosity=2)
