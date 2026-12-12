import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
sys.path.append(str(Path(__file__).resolve().parents[1]))
from hr_offboarding import execute, plan, read_log, validate

FULL = dict(role="mentor", staff_id="64f000000000000000000001", document="ariza",
            reason="Shaxsiy sabab bilan ishdan bo'shashni so'radi",
            handover_to="bm-01")


def fake_api(base_url="http://127.0.0.1:7000", staff=True, patch_ok=True):
    rows = [{"_id": "64f000000000000000000001", "role": "mentor", "firstname": "Test",
             "lastname": "Mentor", "isActive": True, "phone": "998900000001",
             "groups": ["g1", "g2"]}] if staff else []
    return SimpleNamespace(
        base_url=base_url,
        token="t",
        session_lock=__import__("asyncio").Lock(),
        get=AsyncMock(return_value={"success": True, "status": 200, "data": rows}),
        patch=AsyncMock(return_value={"success": patch_ok, "status": 200 if patch_ok else 400,
                                      "message": "OK" if patch_ok else "xato"}),
    )


class PlanTests(unittest.TestCase):
    def test_missing_fields_are_asked_once_and_nothing_is_written(self):
        reply = plan(role="mentor", staff_id="", document="ariza", reason="")
        self.assertFalse(reply["success"])
        self.assertEqual(reply["status"], 400)
        self.assertIn("staff_id", reply["missing_fields"])
        self.assertIn("reason", reply["missing_fields"])
        self.assertIn("handover_to", reply["missing_fields"])
        self.assertEqual(reply["draft"]["role"], "mentor")

    def test_bad_role_and_document_are_rejected(self):
        reply = plan(role="direktor", staff_id="1", document="telegram",
                     reason="juda uzun sabab", handover_to="bm")
        self.assertFalse(reply["success"])
        self.assertIn("role", reply["invalid_fields"])
        self.assertIn("document", reply["invalid_fields"])

    def test_full_plan_has_six_steps_and_two_api_actions(self):
        reply = plan(**FULL)
        self.assertTrue(reply["ready_to_execute"])
        self.assertEqual(len(reply["checklist"]), 6)
        keys = [step["key"] for step in reply["checklist"]]
        self.assertEqual(keys, ["document", "account_disable", "groups_detach",
                                "handover", "final_settlement", "resigned_mark"])
        actions = [step for step in reply["checklist"] if step.get("action")]
        self.assertEqual(len(actions), 2)
        self.assertEqual(actions[0]["action"]["body"], {"isActive": False})
        self.assertEqual(actions[1]["action"]["body"], {"groupIds": []})
        self.assertTrue(reply["draft"]["record_kept"])

    def test_last_working_day_format_is_checked(self):
        self.assertFalse(validate(last_working_day="12.12.2026", **FULL)["invalid_fields"] == {})
        self.assertEqual(validate(last_working_day="2026-12-13", **FULL)["invalid_fields"], {})


class ExecuteTests(unittest.IsolatedAsyncioTestCase):
    async def test_dry_run_sends_no_request(self):
        api = fake_api()
        reply = await execute(api, **FULL)
        self.assertTrue(reply["success"])
        self.assertEqual(reply["data"]["network_calls"], 0)
        api.get.assert_not_awaited()
        api.patch.assert_not_awaited()

    async def test_apply_without_confirm_is_refused(self):
        api = fake_api()
        reply = await execute(api, **FULL, apply=True)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["status"], 409)
        api.patch.assert_not_awaited()

    async def test_production_base_is_refused(self):
        api = fake_api(base_url="https://mars-backend-six.vercel.app")
        reply = await execute(api, **FULL, confirm=True, apply=True)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["status"], 403)
        api.patch.assert_not_awaited()

    async def test_apply_deactivates_detaches_and_logs_reason(self):
        api = fake_api()
        with tempfile.TemporaryDirectory() as folder:
            ledger = os.path.join(folder, "offboarding.test.json")
            with patch.dict(os.environ, {"MARS_OFFBOARD_LEDGER": ledger}):
                reply = await execute(api, **FULL, confirm=True, apply=True)
                self.assertTrue(reply["success"])
                record = reply["data"]["record"]
                self.assertEqual(record["status"], "bo'shagan")
                self.assertEqual(record["reason"], FULL["reason"])
                self.assertEqual(record["groups_before"], ["g1", "g2"])
                self.assertEqual(reply["data"]["steps_done"], ["account_disable", "groups_detach"])
                path = "/api/branch/staff-accounts/mentor/64f000000000000000000001"
                calls = [call.args for call in api.patch.await_args_list]
                self.assertEqual(calls, [(path, {"isActive": False}), (path, {"groupIds": []})])
                stored = json.loads(Path(ledger).read_text(encoding="utf-8"))
                self.assertEqual(len(stored["records"]), 1)
                self.assertEqual(read_log()["data"]["total"], 1)

    async def test_unknown_staff_id_writes_nothing(self):
        api = fake_api(staff=False)
        reply = await execute(api, **FULL, confirm=True, apply=True)
        self.assertFalse(reply["success"])
        self.assertEqual(reply["status"], 404)
        api.patch.assert_not_awaited()

    async def test_ledger_must_end_with_test_json(self):
        with patch.dict(os.environ, {"MARS_OFFBOARD_LEDGER": "C:/tmp/offboarding.json"}):
            self.assertFalse(read_log()["success"])
            reply = await execute(fake_api(), **FULL, confirm=True, apply=True)
            api_note = reply.get("data", {})
            self.assertTrue("steps_done" in api_note)
