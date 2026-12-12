# PENDING_CONFIGURATION — HR recruitment / Telegram

Status: 2026-12-12. Owner: Muhammadali (Chihuahua). Batch 2.

The workflow code is ready and tested. These values are missing, so real
publication is **blocked**. Nothing was invented and nothing was sent.

## 1. Missing credentials

| Item | Env var | Who provides | Note |
|---|---|---|---|
| Telegram bot token | `MARS_TG_BOT_TOKEN` | owner | give it privately, not in chat or Git |

Store it in `mcp-servers/mars_hr/.env` (that path is git-ignored) or in the
Hermes MCP server env block.

## 2. Missing TEST group

| Item | Env var | Needed info |
|---|---|---|
| TEST group id | `MARS_TG_TEST_CHAT_ID` | id like `-100…`, group title containing `TEST` |
| Allowed list | `MARS_TG_ALLOWED_TEST_CHATS` | optional extra test ids |
| Blocked list | `MARS_TG_BLOCKED_CHATS` | production or public ids that must never be used |

Requirements for the group:

- It is a separate TEST group. It is not a production or public group.
- The group title contains `TEST`.
- The bot is a member and has "send messages" and "read basic info".

## 3. Missing permissions / decisions

| Item | Owner |
|---|---|
| Confirm whether `Chilonzor` is a real branch or only a test fixture | owner / COO |
| Confirm that a test vacancy may be published in the TEST group | owner |
| Bot `getChat` + `sendMessage` rights | owner (Telegram admin) |

## 4. What works without the configuration

- Vacancy request, validation, card, approval, uz/ru announcements, fact check.
- The whole TEST guard: allow-list, TEST title check, duplicate block.
- Offline publication through the mock transport (reported as mock, never real).
- 23 offline tests and the MCP stdio server.

## 5. After the values are added

```bash
mcp-servers/mars_lms/.venv/Scripts/python.exe mcp-servers/mars_hr/demo/scenario.py
```

Then the run reports `PUBLISHED` with `real_publication: true`, saves
`message_id`, `chat_id` and `published_at`, and screenshot 2 can be taken from
the real TEST group.
