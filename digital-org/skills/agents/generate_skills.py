#!/usr/bin/env python3
"""Har agent uchun SKILL.md yasaydi: qaysi endpointga qaysi method bilan so'rov yuboradi.

Manba: digital-org/security/rbac_matrix.json + digital-org/mcp/servers.json.
Ishlatish: python digital-org/skills/agents/generate_skills.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RBAC = ROOT / "digital-org" / "security" / "rbac_matrix.json"
SERVERS = ROOT / "digital-org" / "mcp" / "servers.json"
OUT = ROOT / "digital-org" / "skills" / "agents"

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")

TITLES = {
    "orchestrator": ("Orchestrator", "mars-ai-orchestrator"),
    "ceo-strategist": ("CEO Strategist", "mars-ai-ceo"),
    "academic-manager": ("Academic Manager", "mars-ai-academic"),
    "branch-manager": ("Branch Manager", "mars-ai-branch"),
    "finance-payroll": ("Finance & Payroll", "mars-ai-finance"),
    "auditor-security": ("Auditor & Security", "mars-ai-auditor"),
    "mentor-assistant": ("Mentor Assistant", "mars-ai-mentor"),
    "tutor-intern": ("Tutor & Intern", "mars-ai-tutor"),
    "student-parent": ("Student & Parent", "mars-ai-student"),
}


def split_methods(entry: str) -> tuple[list[str], str]:
    """`POST/PATCH /api/finance/payments` → (["POST", "PATCH"], "/api/finance/payments")."""
    entry = entry.strip()
    m = re.match(r"^((?:GET|POST|PUT|PATCH|DELETE)(?:\s*/\s*(?:GET|POST|PUT|PATCH|DELETE))*)\s+(.+)$", entry)
    if not m:
        return ["GET"], entry
    methods = re.findall(r"GET|POST|PUT|PATCH|DELETE", m.group(1))
    return methods, m.group(2)


def methods_of(entries: list[str]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {m: [] for m in METHODS}
    for entry in entries:
        methods, path = split_methods(entry)
        for method in methods:
            if path not in out[method]:
                out[method].append(path)
    return out


def servers_for(agent: str, servers: dict) -> list[str]:
    names = []
    for srv in servers.get("servers", []):
        if agent in (srv.get("agents") or []):
            names.append(f"`{srv['name']}`")
    note = " (o'z papkasi)" if agent != "orchestrator" else ""
    seen, unique = set(), []
    for n in names:
        key = n.split(" (o'z")[0]
        if key in seen:
            continue
        seen.add(key)
        unique.append(n if "obsidian" not in n else f"`mcp-obsidian-rag`{note}")
    if not any("obsidian" in n for n in unique):
        unique.append(f"`mcp-obsidian-rag`{note}")
    return unique


def render(agent: str, spec: dict, servers: list[str]) -> str:
    title, profile = TITLES.get(agent, (agent, f"mars-ai-{agent}"))
    level = spec.get("level", "?")
    branch = "ha — faqat o'z `branchId`" if spec.get("branch_scoped") else "yo'q — global o'qiydi"
    r = methods_of(spec.get("read") or [])
    w = methods_of(spec.get("write") or [])
    deny = spec.get("deny") or []

    lines = [
        f"# SKILL — {title} (`{profile}`)",
        "",
        f"**Daraja:** {level} · **Filial chegarasi:** {branch}",
        f"**MCP serverlar:** {', '.join(servers)}",
        "**Auth:** har so'rovdan oldin `POST /api/auth/login` → `GET /api/auth/me`.",
        "Token faqat xotirada; logga, Obsidian'ga, chatga chiqmaydi.",
        "",
        "## Qayerga qaysi method bilan so'rov yuboradi",
        "",
        "| Method | Endpointlar | Izoh |",
        "|---|---|---|",
    ]
    notes = {
        "GET": "o'qish — davr (`period`) yoki `date` majburiy",
        "POST": "yaratish — guardrail: `security_sandbox.check()`",
        "PUT": "to'liq almashtirish — sabab (`reason`) majburiy",
        "PATCH": "qismiy o'zgartirish — sabab (`reason`) majburiy",
        "DELETE": "o'chirish — faqat inson tasdig'i bilan (odatda `deny`)",
    }
    for m in METHODS:
        paths = r[m] + [p for p in w[m] if p not in r[m]]
        if not paths:
            continue
        lines.append(f"| **{m}** | " + "<br>".join(f"`{p}`" for p in paths) + f" | {notes[m]} |")
    if deny:
        lines += ["", "## Rad etilgan (deny)", ""]
        lines += [f"- `{d}`" for d in deny]
    lines += [
        "",
        "## To'xtash sharti",
        "",
        "1. `401` → 1 marta `POST /api/auth/refresh`; yana `401` → odamga eskalatsiya.",
        "2. `403` → bu endpoint shu agentga yo'q; boshqa agentga yo'naltir, takroriy `403` → CTO.",
        "3. `428` → inson tasdig'i kerak; amal bajarilmagan deb qayd etiladi.",
        "4. `guardrails.decision != ALLOW` → so'rov yuborilmaydi, sabab yoziladi.",
        "5. Davr ko'rsatilmagan hisobot so'ralmasa — `GET` yuborilmaydi.",
        "",
        "## Natija",
        "",
        "Yagona konvert: `error / status_code / message / endpoint / details` + `task_id`.",
        "Har chaqiruv `audit_log.py` ga yoziladi (`agent`, `tool`, `status`, `branch_id`).",
        "",
        f"Manba: `digital-org/security/rbac_matrix.json` → `agents.{agent}`.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    rbac = json.loads(RBAC.read_text(encoding="utf-8"))
    servers = json.loads(SERVERS.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    written = []
    for agent, spec in rbac["agents"].items():
        path = OUT / f"{agent}.md"
        path.write_text(render(agent, spec, servers_for(agent, servers)), encoding="utf-8")
        written.append(path.relative_to(ROOT).as_posix())
    index = ["# Agent SKILL indeksi", "", "Har agent uchun bitta fayl: qaysi endpointga qaysi method.", ""]
    for agent in rbac["agents"]:
        title = TITLES.get(agent, (agent, ""))[0]
        index.append(f"- [{title}]({agent}.md) — `mars-ai-{agent}`")
    (OUT / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"{len(written)} skill yozildi")
    for w in written:
        print(w)


if __name__ == "__main__":
    main()
