"""HR-S: human approval layer — the model can never trigger a write by itself."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import httpx

sys.path.append(str(Path(__file__).resolve().parents[1]))
from approval import ApprovalStore, execute_approved, is_test_backend  # noqa: E402
from approval_bot import ApprovalBot  # noqa: E402
from approval_tools import register_approval_tools  # noqa: E402
from scoped_client import LMSClient  # noqa: E402

MANAGER, STRANGER, EMPLOYEE = 1001, 2002, 3003


class FakeMCP:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def deco(fn):
            self.tools[fn.__name__] = fn
            return fn
        return deco


class FakeTelegram:
    def __init__(self):
        self.calls, self._next = [], 500

    async def call(self, method, **params):
        self.calls.append((method, params))
        self._next += 1
        return {"message_id": self._next} if method == "sendMessage" else True

    def texts(self):
        return [p.get("text", "") for _, p in self.calls]


class Backend:
    """Records every request; any write is a test failure unless explicitly expected."""

    def __init__(self):
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        if request.method == "POST" and request.url.path == "/api/auth/login":
            return httpx.Response(200, json={"token": "t", "role": "admin"})
        if request.method == "POST" and request.url.path == "/api/branch/staff-accounts":
            body = json.loads(request.content)
            return httpx.Response(201, json={"success": True, "message": "Hodim yaratildi",
                                             "staff": {"_id": "s1", "phone": body["phone"], "password": body["password"]}})
        if request.method == "PATCH":
            return httpx.Response(200, json={"success": True, "message": "Yangilandi"})
        return httpx.Response(404, json={"success": False, "message": "not found"})

    def writes(self):
        return [r for r in self.requests if r.method in ("POST", "PATCH") and r.url.path != "/api/auth/login"]


class ApprovalLayerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["MARS_HR_MANAGER_TELEGRAM_IDS"] = str(MANAGER)
        os.environ.pop("MARS_APPROVAL_TTL_SECONDS", None)
        self.now = [1_000_000.0]
        self.store = ApprovalStore(Path(self.tmp.name) / "p.sqlite3", Path(self.tmp.name) / "audit.jsonl",
                                   clock=lambda: self.now[0])
        self.backend = Backend()
        self.api = LMSClient("http://127.0.0.1:7000", transport=httpx.MockTransport(self.backend))
        await self.api.login("fixture", "fixture")
        self.mcp = FakeMCP()
        register_approval_tools(self.mcp, lambda payload: payload, store_factory=lambda: self.store)
        self.tg = FakeTelegram()
        self.bot = ApprovalBot(self.tg, self.store, self.api)

    async def asyncTearDown(self):
        self.tmp.cleanup()

    async def create_staff(self, **extra):
        return await self.mcp.tools["staff_create"](role="mentor", firstname="Ali", lastname="Valiyev",
                                                    phone="+998901234567", email="ali@example.com", **extra)

    def audit(self):
        return [json.loads(line) for line in Path(self.tmp.name, "audit.jsonl").read_text(encoding="utf-8").splitlines()]

    async def press(self, user_id, kind, action_id):
        await self.bot.on_callback({"id": "cb", "from": {"id": user_id}, "data": f"{kind}:{action_id}"})

    # --- the acceptance criterion -------------------------------------------------
    async def test_model_confirm_true_never_writes(self):
        res = await self.create_staff(confirm=True)
        self.assertEqual(res["status"], 202)
        self.assertFalse(res["data"]["written"])
        self.assertIn("e'tiborsiz", res["data"]["note"])
        for tool, args in (("staff_offboard", dict(role="mentor", staff_id="s1", document="ariza",
                                                   reason="O'z xohishi bilan", handover_to="Dilnoza")),
                           ("staff_block", dict(role="mentor", staff_id="s1", reason="Akkaunt o'g'irlangan bo'lishi mumkin"))):
            out = await self.mcp.tools[tool](confirm=True, **args)
            self.assertEqual(out["status"], 202, tool)
        self.assertEqual(self.backend.writes(), [], "a tool wrote to the backend without a human approval")
        self.assertEqual({a["status"] for a in self.store.unnotified()}, {"pending"})

    async def test_execute_refuses_unapproved_action(self):
        action_id = (await self.create_staff(confirm=True))["data"]["pending_action_id"]
        out = await execute_approved(self.store, self.api, action_id)
        self.assertFalse(out["success"])
        self.assertEqual(self.backend.writes(), [])

    # --- telegram buttons ------------------------------------------------------------
    async def test_manager_button_approves_and_writes_once(self):
        action_id = (await self.create_staff(employee_telegram_id=EMPLOYEE))["data"]["pending_action_id"]
        await self.bot.notify_new()
        sent = [p for m, p in self.tg.calls if m == "sendMessage"]
        self.assertEqual(sent[0]["chat_id"], MANAGER)
        self.assertEqual(sent[0]["reply_markup"]["inline_keyboard"][0][0]["callback_data"], f"ap:{action_id}")
        await self.press(MANAGER, "ap", action_id)
        await self.press(MANAGER, "ap", action_id)  # double press
        writes = self.backend.writes()
        self.assertEqual(len(writes), 1)
        self.assertEqual(self.store.get(action_id)["status"], "executed")
        password = json.loads(writes[0].content)["password"]
        dm = [p for m, p in self.tg.calls if m == "sendMessage" and p["chat_id"] == EMPLOYEE]
        self.assertEqual(len(dm), 1)
        self.assertTrue(dm[0]["protect_content"])
        self.assertIn(password, dm[0]["text"])
        manager_texts = [p.get("text", "") for m, p in self.tg.calls if p.get("chat_id") == MANAGER]
        self.assertFalse(any(password in t for t in manager_texts), "password shown in the approval chat")

    async def test_stranger_button_is_refused_and_audited(self):
        action_id = (await self.create_staff())["data"]["pending_action_id"]
        await self.press(STRANGER, "ap", action_id)
        self.assertEqual(self.backend.writes(), [])
        self.assertEqual(self.store.get(action_id)["status"], "pending")
        answer = [p for m, p in self.tg.calls if m == "answerCallbackQuery"][-1]
        self.assertTrue(answer["show_alert"])
        self.assertIn("denied_not_manager", [e["event"] for e in self.audit()])

    async def test_reject_button_never_writes(self):
        action_id = (await self.create_staff())["data"]["pending_action_id"]
        await self.press(MANAGER, "rj", action_id)
        await self.press(MANAGER, "ap", action_id)
        self.assertEqual(self.backend.writes(), [])
        self.assertEqual(self.store.get(action_id)["status"], "rejected")

    async def test_expired_after_30_minutes(self):
        action_id = (await self.create_staff())["data"]["pending_action_id"]
        self.now[0] += 30 * 60 + 1
        await self.press(MANAGER, "ap", action_id)
        self.assertEqual(self.backend.writes(), [])
        self.assertEqual(self.store.get(action_id)["status"], "expired")

    async def test_offboard_and_block_write_only_after_approval(self):
        off = (await self.mcp.tools["staff_offboard"](role="tutor", staff_id="t9", document="rahbar_qarori",
                                                     reason="Shartnoma tugadi", handover_to="Bobur"))["data"]["pending_action_id"]
        blk = (await self.mcp.tools["staff_block"](role="mentor", staff_id="m7",
                                                  reason="Parol sizib chiqqan, vaqtincha"))["data"]["pending_action_id"]
        self.assertEqual(self.backend.writes(), [])
        await self.press(MANAGER, "ap", off)
        await self.press(MANAGER, "ap", blk)
        bodies = [(r.url.path, json.loads(r.content)) for r in self.backend.writes()]
        self.assertEqual(bodies, [("/api/branch/staff-accounts/tutor/t9", {"isActive": False}),
                                  ("/api/branch/staff-accounts/tutor/t9", {"groupIds": []}),
                                  ("/api/branch/staff-accounts/mentor/m7", {"isActive": False})])

    # --- passwords never reach the model, the audit log or the store after delivery --------
    async def test_password_never_in_tool_result_audit_or_store(self):
        res = await self.create_staff()
        action_id = res["data"]["pending_action_id"]
        self.assertNotIn("password", json.dumps(res))
        self.assertNotIn("password", self.mcp.tools["staff_create"].__code__.co_varnames)
        status = await self.mcp.tools["pending_action_status"](action_id)
        self.assertNotIn("secret", json.dumps(status))
        await self.press(MANAGER, "ap", action_id)
        password = json.loads(self.backend.writes()[0].content)["password"]
        self.assertGreaterEqual(len(password), 12)
        self.assertNotIn(password, Path(self.tmp.name, "audit.jsonl").read_text(encoding="utf-8"))
        self.assertNotIn(password, json.dumps(self.store.get(action_id)))  # backend echoed it; result is redacted
        self.assertIsNone(self.store.take_secret(action_id), "secret kept after delivery")

    async def test_validation_errors_create_nothing(self):
        res = await self.mcp.tools["staff_create"](role="boss", firstname="A", lastname="", phone="123")
        self.assertEqual(res["status"], 400)
        self.assertEqual(self.store.unnotified(), [])

    async def test_production_backend_is_refused(self):
        self.assertFalse(is_test_backend("https://mars-backend-uvh8.onrender.com"))
        self.assertFalse(is_test_backend("https://mars-backend-six.vercel.app"))
        self.assertTrue(is_test_backend("http://127.0.0.1:7000"))
        prod = LMSClient("https://mars-backend-uvh8.onrender.com", transport=httpx.MockTransport(self.backend))
        await prod.login("fixture", "fixture")
        action_id = (await self.create_staff())["data"]["pending_action_id"]
        self.store.decide(action_id, MANAGER, approve=True)
        out = await execute_approved(self.store, prod, action_id)
        self.assertEqual(out["status"], 403)
        self.assertEqual(self.backend.writes(), [])


class StdioProtocolTests(unittest.IsolatedAsyncioTestCase):
    """The model talks MCP over stdio: confirm=true through the real server writes nothing."""

    async def test_real_stdio_confirm_true_only_creates_pending_action(self):
        from mcp import StdioServerParameters
        from smoke import connected_client
        from tests.test_agent_workflows import agent_backend

        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, agent_backend() as (url, calls):
            env = {"MARS_API_URL": url, "MARS_APPROVAL_DB": str(Path(tmp) / "p.sqlite3"),
                   "MARS_APPROVAL_AUDIT": str(Path(tmp) / "a.jsonl"), "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
            params = StdioServerParameters(command=sys.executable, args=[str(root / "server.py")], env=env)
            async with connected_client(params) as client:
                out = await client.call_tool("staff_create", {
                    "role": "mentor", "firstname": "Ali", "lastname": "Valiyev",
                    "phone": "+998901234567", "confirm": True})
                data = out.structuredContent
                self.assertFalse(out.isError)
                self.assertEqual(data["status"], 202)
                self.assertFalse(data["data"]["written"])
                self.assertNotIn("password", json.dumps(data))
                status = await client.call_tool("pending_action_status",
                                                {"pending_action_id": data["data"]["pending_action_id"]})
                self.assertEqual(status.structuredContent["data"]["status"], "pending")
            self.assertFalse([c for c in calls if c[0] in ("POST", "PATCH")], calls)


if __name__ == "__main__":
    unittest.main()
