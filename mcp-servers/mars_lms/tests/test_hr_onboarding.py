import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from mcp.server.fastmcp import FastMCP

from hr_onboarding import StaffOnboarding, approve, register_hr_tools, validate


BRANCH = "a" * 24
FIELDS = {"branch_id": BRANCH, "role": "tutor", "firstname": "Fixture",
          "lastname": "Employee", "phone": "998901234567"}
PASSWORD = "fixture-initial-password"


class OnboardingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.directory = Path(fixture.name)
        self.requests = []
        self.auth_status = 200
        self.creation_status = 201
        self.workflow = StaffOnboarding({"MARS_PHONE": "fixture-admin", "MARS_PASSWORD": "fixture-admin-password"},
                                        self.directory, httpx.MockTransport(self.backend))

    async def backend(self, request):
        self.requests.append(request)
        self.assertEqual(request.url.host, "mars-backend-six.vercel.app")
        if request.url.path == "/api/auth/login":
            return httpx.Response(self.auth_status, json={"token": "fixture", "role": "admin"})
        self.assertEqual(request.headers["Authorization"], "Bearer fixture")
        if request.url.path == "/api/branch/me":
            return httpx.Response(200, json={"branch": {"_id": BRANCH}})
        self.assertEqual(request.url.path, "/api/branch/staff-accounts")
        if request.method == "GET":
            return httpx.Response(200, json={"accounts": [{"role": "tutor", "phone": "private-field"}]})
        return httpx.Response(self.creation_status, json={"phone": "private-field"})

    def writes(self):
        return [request for request in self.requests if request.method == "POST"
                and request.url.path != "/api/auth/login"]

    async def test_partial_intake_and_explicit_role_limits(self):
        self.assertEqual(validate({"role": "tutor"})["missing"], ["branch_id", "firstname", "lastname", "phone"])
        for role in ("bm", "auditor", "admin"):
            with self.assertRaises(ValueError):
                approve(self.directory, dict(FIELDS, role=role), PASSWORD)
        self.assertEqual((await self.workflow.create("a" * 32))["status"], 404)
        self.assertFalse(self.requests)

    async def test_concurrent_attempts_create_exactly_one_account(self):
        reference = approve(self.directory, FIELDS, PASSWORD)
        results = await asyncio.gather(self.workflow.create(reference), self.workflow.create(reference))
        self.assertEqual(sum(result["success"] for result in results), 1)
        self.assertEqual(len(self.writes()), 1)
        self.assertEqual(json.loads(self.writes()[0].content),
                         {key: value for key, value in FIELDS.items() if key != "branch_id"} | {"password": PASSWORD})
        self.assertNotIn(PASSWORD, json.dumps(results))
        self.assertNotIn("private-field", json.dumps(results))
        self.assertFalse(list(self.directory.iterdir()))

    async def test_wrong_branch_expired_approval_and_denied_login(self):
        wrong = approve(self.directory, dict(FIELDS, branch_id="b" * 24), PASSWORD)
        self.assertEqual((await self.workflow.create(wrong))["status"], 403)
        with patch("hr_onboarding.time.time", return_value=1):
            expired = approve(self.directory, FIELDS, PASSWORD)
        self.assertEqual((await self.workflow.create(expired))["status"], 410)
        retained = approve(self.directory, FIELDS, PASSWORD)
        self.auth_status = 401
        self.assertEqual((await self.workflow.create(retained))["status"], 401)
        self.assertTrue((self.directory / retained).exists())
        self.assertFalse(self.writes())

    async def test_sanitized_roster_and_conflict(self):
        roster = await self.workflow.list_accounts(BRANCH)
        self.assertEqual(roster["data"]["sample_by_role"], {"tutor": 1})
        self.assertNotIn("private-field", json.dumps(roster))
        self.creation_status = 409
        reference = approve(self.directory, FIELDS, PASSWORD)
        self.assertIn("conflicts", (await self.workflow.create(reference))["message"])
        self.assertEqual((await self.workflow.create(reference))["status"], 404)
        self.assertEqual(len(self.writes()), 1)

    async def test_uncertain_write_consumes_approval(self):
        self.creation_status = 503
        reference = approve(self.directory, FIELDS, PASSWORD)
        self.assertIn("outcome uncertain", (await self.workflow.create(reference))["message"])
        self.assertEqual((await self.workflow.create(reference))["status"], 404)
        self.assertEqual(len(self.writes()), 1)

    async def test_assistant_registers_validation_only(self):
        server = FastMCP("fixture")
        register_hr_tools(server, {}, lambda payload: payload, allow_account_access=False)
        tools = await server.list_tools()
        self.assertEqual({tool.name for tool in tools}, {"validate_staff_onboarding"})
