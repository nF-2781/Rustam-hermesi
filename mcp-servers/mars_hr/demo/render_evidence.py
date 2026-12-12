"""Render the recorded conversation as a chat-style HTML page for a screenshot.

Input: evidence/hr-recruitment-2026-12-12/conversation.json (from scenario.py).
Output: conversation.html in the same folder.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[3] / "evidence" / "hr-recruitment-2026-12-12"

NAMES = {"branch_manager": "Filial manager", "hr_manager": "HR Manager (mars-hr)",
         "ai_recruiter": "AI-Recruiter"}


def main() -> int:
    data = json.loads((EVIDENCE / "conversation.json").read_text(encoding="utf-8"))
    rows = []
    for item in data["dialogue"]:
        side = "left" if item["role"] == "branch_manager" else "right"
        rows.append(
            f'<div class="row {side}"><div class="bubble"><div class="who">'
            f'{html.escape(NAMES.get(item["role"], item["name"]))}'
            f'<span class="role">{html.escape(item["role"])}</span></div>'
            f'<pre>{html.escape(item["text"])}</pre></div></div>'
        )
    telegram = data["real_telegram"]
    status = (
        f'Publicaton: <b>{html.escape(str(telegram["code"]))}</b> — Telegram TEST group is not '
        f'configured ({html.escape(", ".join(telegram["missing"]) or "none")}). Nothing was sent.'
    )
    page = f"""<!doctype html>
<html lang="uz"><head><meta charset="utf-8"><title>MARS HR — test suhbati</title>
<style>
 body{{margin:0;background:#eef1f6;font-family:'Segoe UI',Arial,sans-serif;color:#14213d}}
 header{{background:#0d1b3e;color:#fff;padding:56px 26px 18px}}
 header h1{{margin:0;font-size:19px}} header p{{margin:6px 0 0;font-size:13px;color:#b9c6e6}}
 .box{{max-width:920px;margin:0 auto;padding:18px 22px 34px}}
 .note{{background:#fff3cd;border:1px solid #e0c369;border-radius:8px;padding:10px 14px;
   font-size:13px;margin:14px 0}}
 .row{{display:flex;margin:10px 0}} .row.right{{justify-content:flex-end}}
 .bubble{{max-width:78%;background:#fff;border-radius:12px;padding:10px 14px;
   box-shadow:0 1px 3px rgba(20,33,61,.12)}}
 .row.right .bubble{{background:#e8f0ff;border:1px solid #c6d8ff}}
 .who{{font-weight:600;font-size:13px;margin-bottom:6px;color:#0d1b3e}}
 .role{{font-weight:400;color:#6b7a99;margin-left:8px;font-size:11px}}
 pre{{margin:0;white-space:pre-wrap;font-family:inherit;font-size:13.5px;line-height:1.5}}
 .vac{{background:#0d1b3e;color:#dbe6ff;border-radius:8px;padding:12px 16px;font-size:13px;
   margin-top:12px}}
 code{{background:#dde5f5;padding:1px 5px;border-radius:4px;font-size:12px}}
</style></head><body>
<header><h1>MARS HR — vacancy creation &amp; recruitment (Batch 2, test run)</h1>
<p>mcp-servers/mars_hr · real workflow run · 2026-12-12 · test data only</p></header>
<div class="box">
<div class="note"><b>{status}</b><br>Below: actual transcript produced by
<code>demo/scenario.py</code> against the workflow code that the MCP tools call.
No MARS production system was contacted.</div>
{''.join(rows)}
<div class="vac"><b>Offline mock run (not real Telegram) — do not read as a publication.</b><br>
Vacancy ID: {html.escape(data['vacancy']['vacancy_id'])} ·
mock status: {html.escape(data['vacancy']['status'])} ·
history: {html.escape(' → '.join(step['status'] for step in data['vacancy']['history']))}<br>
Mock gate check: {html.escape(str(data['mock_telegram']['code']))} ·
duplicate guard: {html.escape(str(data['mock_telegram']['duplicate_attempt']))} ·
mock message_id: {html.escape(str((data['mock_telegram']['publication'] or {}).get('message_id')))}</div>
</div></body></html>"""
    (EVIDENCE / "conversation.html").write_text(page, encoding="utf-8")
    print(EVIDENCE / "conversation.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
