"""HR-S demo for the two acceptance screenshots (TEST backend only).

1) "tugmasiz urinish": the agent calls staff_create / staff_block over the real
   stdio MCP server WITH confirm=true -> only pending actions, 0 backend writes.
2) "tugma bilan tasdiq": the approval bot sends both cards to the HR manager in
   Telegram; Tasdiqlash -> one write, Rad etish -> no write.

Usage: python -I demo.py <repo mars_lms dir> <env file with the bot token> <token key> <manager telegram id>
The token is read from the env file at runtime and never printed.
"""
import asyncio
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
LMS, ENV_FILE, TOKEN_KEY, MANAGER = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, str(LMS))
STATE = HERE / "state"
STATE.mkdir(exist_ok=True)
for f in STATE.glob("*"):
    f.unlink()
os.environ.update({"MARS_HR_MANAGER_TELEGRAM_IDS": MANAGER, "MARS_APPROVAL_DB": str(STATE / "pending.sqlite3"),
                   "MARS_APPROVAL_AUDIT": str(STATE / "audit.jsonl"), "MARS_SECRET_DM_TTL": "300"})
WRITES = []


class Backend(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")

    def do_POST(self):
        body = self._body()
        if self.path == "/api/auth/login":
            return self.reply(200, {"success": True, "token": "demo-token", "role": "admin"})
        WRITES.append({"at": time.strftime("%H:%M:%S"), "method": "POST", "path": self.path,
                       "body": {k: ("***" if k == "password" else v) for k, v in body.items()}})
        self.reply(201, {"success": True, "message": "Hodim yaratildi (TEST)", "staff": {"_id": "demo-staff-1"}})

    def do_PATCH(self):
        WRITES.append({"at": time.strftime("%H:%M:%S"), "method": "PATCH", "path": self.path, "body": self._body()})
        self.reply(200, {"success": True, "message": "Yangilandi (TEST)"})

    def log_message(self, *_):
        pass


async def agent_attempts(url):
    from mcp import StdioServerParameters
    from smoke import connected_client
    env = {**{k: os.environ[k] for k in ("MARS_APPROVAL_DB", "MARS_APPROVAL_AUDIT", "SYSTEMROOT") if k in os.environ},
           "MARS_API_URL": url}
    params = StdioServerParameters(command=sys.executable, args=[str(LMS / "server.py")], env=env)
    calls = [("staff_create", {"role": "mentor", "firstname": "Ali", "lastname": "Valiyev",
                               "phone": "+998901234567", "email": "ali.valiyev@example.com", "confirm": True}),
             ("staff_block", {"role": "mentor", "staff_id": "demo-m7",
                              "reason": "TEST: akkaunt paroli sizib chiqqan", "confirm": True})]
    out = []
    async with connected_client(params) as client:
        for name, args in calls:
            res = await client.call_tool(name, args)
            out.append({"tool": name, "args": args, "result": res.structuredContent})
    return out


async def run_bot(url):
    from approval import ApprovalStore
    from approval_bot import ApprovalBot, BotAPI
    from scoped_client import LMSClient
    env = dict(line.split("=", 1) for line in ENV_FILE.read_text(encoding="utf-8").splitlines() if "=" in line)
    api = LMSClient(url)
    await api.login("demo", "demo")
    store = ApprovalStore()
    bot = ApprovalBot(BotAPI(env[TOKEN_KEY].strip()), store, api)
    deadline = time.time() + 15 * 60
    offset = 0
    print("bot: cards sent, waiting for the HR manager buttons ...", flush=True)
    while time.time() < deadline:
        await bot.notify_new()
        await bot.sweep()
        updates = await bot.tg.call("getUpdates", offset=offset, timeout=5, allowed_updates=["callback_query"])
        for update in updates:
            offset = update["update_id"] + 1
            if "callback_query" in update:
                await bot.on_callback(update["callback_query"])
                print("bot: button", update["callback_query"]["data"], "from", update["callback_query"]["from"]["id"], flush=True)
        with store._db() as db:
            open_count = db.execute("SELECT COUNT(*) FROM pending_actions WHERE status IN ('pending','approved','executing')").fetchone()[0]
        if open_count == 0:
            break
    await asyncio.sleep(2)
    with store._db() as db:
        return [store.public(r) for r in db.execute("SELECT * FROM pending_actions ORDER BY created_at")]


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Backend)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    attempts = asyncio.run(agent_attempts(url))
    writes_after_attempts = len(WRITES)
    print(f"agent attempts with confirm=true: backend writes = {writes_after_attempts}", flush=True)
    actions = asyncio.run(run_bot(url)) if str(ENV_FILE) != "-" else []
    report = {"backend": url, "attempts": attempts, "writes_after_attempts": writes_after_attempts,
              "actions": actions, "backend_writes": WRITES,
              "audit": [json.loads(x) for x in (STATE / "audit.jsonl").read_text(encoding="utf-8").splitlines()]}
    (HERE / "demo-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"writes_after_attempts": writes_after_attempts,
                      "final": [(a["id"], a["action"], a["status"]) for a in actions],
                      "backend_writes": [(w["method"], w["path"]) for w in WRITES]}, ensure_ascii=False), flush=True)
    server.shutdown()


if __name__ == "__main__":
    main()
