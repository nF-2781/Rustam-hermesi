# Evidence — HR Batch 2 (2026-12-12)

Produced by real runs of `mcp-servers/mars_hr` on the developer machine.
No MARS production system, production database or public Telegram group was used.

## Screenshot 1 — conversation

`screenshot-1-conversation.png` — chat rendering of `conversation.html`, which is
built from `conversation.json`. That JSON is written by `demo/scenario.py` from the
actual tool results, so the text in the picture is the text the workflow returned.

What it shows:

- Filial manager: "Chilonzorga 2 ta mentor kerak."
- HR Manager understands the request and asks for the missing requirements.
- Manager supplies the requirements and says the salary is not specified.
- HR Manager creates `VAC-TEST-20261212-0001` (Mentor, Chilonzor, 2, no salary).
- AI-Recruiter prepares the Uzbek and Russian announcements; fact check passes.
- Publication is **blocked** with `CONFIG_MISSING` because no Telegram TEST group
  is configured. Nothing was sent.
- Footer: the offline mock run reaches `PUBLISHED` (mock_transport) and the second
  send is blocked as `DUPLICATE_PUBLICATION`.

The "Freebuff" chip in the picture is the desktop app UI, not page content.

## Screenshot 2 — real TEST Telegram group

**BLOCKED.** There is no bot token and no confirmed TEST group id, so no real
publication happened and no Telegram screenshot exists. A fake one is not stored.
See `agents/c-level/07-hr/workflows/PENDING_CONFIGURATION.md`.

The exact texts that would be sent are in `announcement-uz.txt` and
`announcement-ru.txt`.

## Other files

| File | Content |
|---|---|
| `conversation.json` | full run record: request, dialogue, real and mock results |
| `conversation.md` | plain transcript |
| `announcement-uz.txt`, `announcement-ru.txt` | generated announcement texts |
| `hr-manager-report.md` | HR Manager report from the run |
| `test-run.txt` | `unittest` output: 23 tests, OK |
| `conversation.html` | rendering source for screenshot 1 |

## Reproduce

```bash
mcp-servers/mars_lms/.venv/Scripts/python.exe -m unittest discover -s mcp-servers/mars_hr/tests -p "test_*.py"
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/scenario.py
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/render_evidence.py
```

All data is test data. `B-TEST-CHILONZOR` / `Chilonzor` comes from
`mcp-servers/mars_hr/fixtures/test_company.json` and is a synthetic fixture, not a
confirmed MARS branch.
