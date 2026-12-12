"""Real stdio check: start the MARS HR MCP server and call its tools."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.session import ClientSession

ROOT = Path(__file__).resolve().parents[1]
REQUEST = "Chilonzorga 2 ta mentor kerak."
REQUESTER = {"agent_id": "branch-manager-chilonzor", "role": "branch_manager",
             "branch_id": "B-TEST-CHILONZOR"}
PAYLOAD = {"requirements": [
    {"uz": "O'zbek tilini erkin bilish", "ru": "Свободное владение узбекским языком"},
    {"uz": "O'quv markazida ish tajribasi", "ru": "Опыт работы в учебном центре"},
]}


def payload(result) -> dict:
    """Read the tool envelope from either structured or text content."""
    if result.structuredContent:
        return result.structuredContent
    return json.loads(result.content[0].text)


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_tools_list_and_full_chain_without_telegram_config(self):
        state = tempfile.mkdtemp()
        env = {"MARS_HR_STATE_DIR": state, "PYTHONPATH": str(ROOT),
               "MARS_TG_BOT_TOKEN": "", "MARS_TG_TEST_CHAT_ID": "",
               "PYTHONIOENCODING": "utf-8"}
        params = StdioServerParameters(command=sys.executable,
                                       args=[str(ROOT / "server.py")], env=env)
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as client:
                await client.initialize()
                tools = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(tools, {
                    "hr_vacancy_request", "hr_vacancy_validate", "hr_vacancy_approve",
                    "hr_recruiter_announcements", "hr_telegram_publish", "hr_vacancy_get",
                    "hr_vacancy_list", "hr_vacancy_report", "hr_recruitment_run"})
                flow = await client.call_tool("hr_recruitment_run", {
                    "vacancy_request": REQUEST, "requester_branch": "B-TEST-CHILONZOR",
                    "payload": PAYLOAD})
                data = payload(flow)
                self.assertFalse(data["success"])
                self.assertEqual(data["code"], "CONFIG_MISSING")
                vacancy_id = data["vacancy_id"]
                card = payload(await client.call_tool("hr_vacancy_get",
                                                      {"vacancy_id": vacancy_id}))
                self.assertEqual(card["data"]["status"], "ANNOUNCEMENT_READY")
                self.assertTrue(card["data"]["announcements"]["uz"]["text"])
                self.assertTrue(card["data"]["announcements"]["ru"]["text"])
                report = payload(await client.call_tool("hr_vacancy_report",
                                                        {"vacancy_id": vacancy_id}))
                self.assertIn("HR Manager hisoboti", report["data"]["report_markdown"])
                self.assertNotIn("MARS_TG_BOT_TOKEN=", json.dumps(data))


if __name__ == "__main__":
    unittest.main(verbosity=2)
