# Telegram integration (TEST only)

Implementation: `mcp-servers/mars_hr/telegram.py`. Tool: `hr_telegram_publish`.

## 1. What exists in the repository

| Item | Status |
|---|---|
| Telegram MCP server for HR | **No.** There is no Telegram MCP server in `mcp-servers/`. |
| `mars_lms` tools | Read-only LMS tools; they do not send messages. |
| Hermes Telegram plugin (`hermes-agent/plugins/platforms/telegram/`) | Chat gateway for the assistant itself, not an HR message API. |
| New HR publisher tool | `hr_telegram_publish` in `mcp-servers/mars_hr/` — Bot API call with TEST guard. |

Because no HR Telegram integration existed, the publisher was written inside the
new HR server. It uses the Telegram Bot API `getChat` + `sendMessage` only.

## 2. Configuration

| Env var | Required | Meaning |
|---|---|---|
| `MARS_TG_BOT_TOKEN` | yes | bot token; never written to Git, logs or chat |
| `MARS_TG_TEST_CHAT_ID` | yes | the one confirmed TEST group id |
| `MARS_TG_ALLOWED_TEST_CHATS` | optional | extra ids, comma separated |
| `MARS_TG_BLOCKED_CHATS` | optional | ids that must never receive a message |
| `MARS_TG_TRANSPORT` | optional | `http` (default) or `mock` for offline runs |
| `MARS_TG_API_BASE` | optional | default `https://api.telegram.org` |
| `MARS_TG_TIMEOUT` | optional | seconds, default 10 |

No value is invented. Without token + chat id the tool returns `CONFIG_MISSING`
and sends nothing.

## 3. Guards before a send

1. Card status is `ANNOUNCEMENT_READY`.
2. Both announcements exist and `fact_check.consistent` is true.
3. Token and chat id are present.
4. Chat id is not in `MARS_TG_BLOCKED_CHATS`.
5. Chat id is in the allow-list (`MARS_TG_ALLOWED_TEST_CHATS` + `MARS_TG_TEST_CHAT_ID`).
6. `getChat` title must contain `TEST` (case-insensitive). Otherwise `PRODUCTION_CHAT_BLOCKED`.
7. No previous publication with the same `vacancy_id + chat_id + version`.

Only then `sendMessage` runs, with both languages in one message.

## 4. Bot permissions needed

| Permission | Why |
|---|---|
| Send messages in the group | `sendMessage` |
| Read basic chat info | `getChat` (title check) |
| Bot added to the group | otherwise `BOT_PERMISSION_DENIED` (403) |

Public channels, broadcast groups and any production group are out of scope.

## 5. Saved metadata

```
publication_id, vacancy_id, chat_id, chat_title, message_id,
published_at (UTC ISO), status, transport (http|mock),
real_publication (bool), dedupe_key, version, languages, characters
```

`real_publication` is `false` for the mock transport. A mock result is never
shown as a real Telegram publication.

## 6. Error codes

| HTTP / cause | Code | Action |
|---|---|---|
| 400 | `INVALID_GROUP_ID` | check chat id |
| 401 | `BOT_TOKEN_INVALID` | owner re-issues token |
| 403 | `BOT_PERMISSION_DENIED` | add bot to group / grant send right |
| 429 | `RATE_LIMITED` (`retry_after`) | wait, then retry |
| timeout / network | `NETWORK_TIMEOUT` | retry later |
| 5xx | `TELEGRAM_API_ERROR` | retry later, report to CTO |
| duplicate | `DUPLICATE_PUBLICATION` | do not resend |

## 7. Current blocker

`PENDING_CONFIGURATION.md` in this folder: bot token, TEST group id and the
owner's confirmation do not exist yet. Real publication has **not** happened.
