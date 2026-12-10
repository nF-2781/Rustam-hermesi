import asyncio
import csv
import json
import sys
from pathlib import Path

import httpx

root = Path.cwd()
sys.path.insert(0, str(root / "aios"))
from guarded_mcp import ReadTransport
from policy import SLOT_ENDPOINT

registry = json.loads((root / "agents/c-level/registry.json").read_text(encoding="utf-8"))
entries = registry["roles"] + registry["specialists"]
with (root / "docs/aios/Agent-Endpoint-Matrix.csv").open(encoding="utf-8", newline="") as stream:
    matrix = list(csv.DictReader(stream))
with (root / "docs/aios/API-Inventory.csv").open(encoding="utf-8", newline="") as stream:
    inventory = list(csv.DictReader(stream))
keys = {(row["Method"], row["Path"]) for row in inventory}
assert len(keys) == len(inventory) == 264
assert {row["Agent"] for row in matrix} == {entry["id"] for entry in entries}
assert {(row["Agent"], row["Tool"]) for row in matrix if row["Runtime"] == "profile"} == {
    (entry["id"], tool) for entry in entries for tool in entry["tools"]}
assert {(row["Method"], row["Path"]) for row in matrix if row["Path"]} <= keys
assert {(row["Method"], row["Path"]) for row in inventory if row["Mapped agents"]} == {
    (row["Method"], row["Path"]) for row in matrix if row["Path"]
}
assert all(row["Path"] != SLOT_ENDPOINT for row in matrix)


async def check_guard():
    seen = []

    async def mock(request):
        seen.append(request)
        return httpx.Response(200, json={"success": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
        transport = ReadTransport(client)
        for path, params in [
            (SLOT_ENDPOINT, {}),
            ("/api/branch/payments", {}),
            ("/api/branch/me", {"branchId": "other"}),
            ("/api/branch/waitlist", {"status": "all", "limit": 25}),
            ("/api/branch/demand-stats", {"threshold": True}),
            ("/api/branch/demand-stats", {"threshold": 8, "branchId": "other"}),
            ("/api/branch/workload-planning", {"maxGroupsPerMentor": 50}),
        ]:
            try:
                await transport.read(path, params)
            except PermissionError:
                continue
            raise AssertionError(f"Unexpected access to {path}")
        assert not seen
        await transport.read("/api/branch/demand-stats", {"threshold": 8})
        await transport.read("/api/branch/workload-planning", {})
        assert all(request.method == "GET" and request.url.host == "mars-backend-six.vercel.app"
                   for request in seen)


asyncio.run(check_guard())
print("PASS: deployed catalog coverage, registry parity, denied routes and queries, fixed GET origin")
