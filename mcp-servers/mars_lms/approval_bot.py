"""HR-S: Telegram approval bot — the only place where a write can be approved.

Run (TEST backend only):
    MARS_APPROVAL_BOT_TOKEN=...            # test bot token, from .env, never logged
    MARS_HR_MANAGER_TELEGRAM_IDS=111,222   # who may press the buttons
    MARS_API_URL=http://127.0.0.1:7000     # test backend
    MARS_PHONE / MARS_PASSWORD             # service account for the approved write
    python approval_bot.py

Loop: every few seconds new pending actions are sent to each HR manager with
inline buttons [Tasdiqlash] [Rad etish]. A press from a non-manager is refused
and audited. Approve -> execute_approved() -> backend write once -> the message
is edited with the result. A generated password goes only to the employee's
private chat (or the approving manager's private chat), is never written to the
audit log, and that message is deleted after MARS_SECRET_DM_TTL seconds.
"""
from __future__ import annotations

import asyncio
import html
import logging
import os
import sys
import time
from typing import Any, Protocol

import httpx

from approval import ApprovalStore, execute_approved, manager_ids
from scoped_client import LMSClient
from scoped_settings import profile_settings

log = logging.getLogger("approval_bot")
SECRET_DM_TTL = int(os.environ.get("MARS_SECRET_DM_TTL", "600"))


class Telegram(Protocol):
    async def call(self, method: str, **params: Any) -> Any: ...


class BotAPI:
    def __init__(self, token: str, transport: httpx.AsyncBaseTransport | None = None):
        self._base = f"https://api.telegram.org/bot{token}/"
        self._client = httpx.AsyncClient(timeout=70, transport=transport)

    async def call(self, method: str, **params: Any) -> Any:
        response = await self._client.post(self._base + method, json=params)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"{method}: {data.get('description')}")  # token is never part of the message
        return data["result"]


def keyboard(action_id: str) -> dict[str, Any]:
    return {"inline_keyboard": [[{"text": "✅ Tasdiqlash", "callback_data": f"ap:{action_id}"},
                                 {"text": "❌ Rad etish", "callback_data": f"rj:{action_id}"}]]}


def card(action: dict[str, Any], footer: str = "") -> str:
    left = max(0, int((action["expires_at"] - time.time()) // 60))
    text = (f"<b>HR tasdiq so'rovi</b> <code>{action['id']}</code>\n"
            f"{html.escape(action['summary'])}\n"
            f"So'ragan: {html.escape(str(action.get('requested_by') or 'agent'))} · muddat: {left} daq\n"
            f"<i>Model tasdiqlay olmaydi — faqat shu tugma.</i>")
    return text + (f"\n\n{footer}" if footer else "")


class ApprovalBot:
    def __init__(self, tg: Telegram, store: ApprovalStore, api: LMSClient):
        self.tg, self.store, self.api = tg, store, api
        self.sent: dict[str, list[tuple[int, int]]] = {}  # action_id -> [(chat_id, message_id)]
        self.pending_deletes: list[tuple[float, int, int]] = []

    async def notify_new(self) -> None:
        for action in self.store.unnotified():
            chats = []
            for chat_id in sorted(manager_ids()):
                try:
                    msg = await self.tg.call("sendMessage", chat_id=chat_id, text=card(action), parse_mode="HTML",
                                             reply_markup=keyboard(action["id"]))
                    chats.append(chat_id)
                    self.sent.setdefault(action["id"], []).append((chat_id, msg["message_id"]))
                except Exception as exc:  # one unreachable manager must not block the others
                    log.warning("notify %s -> %s failed: %s", action["id"], chat_id, exc)
            self.store.mark_notified(action["id"], chats)

    async def _edit_all(self, action_id: str, footer: str) -> None:
        action = self.store.get(action_id)
        for chat_id, message_id in self.sent.get(action_id, []):
            try:
                await self.tg.call("editMessageText", chat_id=chat_id, message_id=message_id,
                                   text=card(action, footer), parse_mode="HTML")
            except Exception as exc:
                log.warning("edit %s failed: %s", action_id, exc)

    async def deliver_secret(self, action: dict[str, Any], approver_id: int) -> str:
        secret = self.store.take_secret(action["id"])
        if not secret:
            return ""
        target = int(action["payload"].get("employee_telegram_id") or 0) or approver_id
        text = (f"Vaqtinchalik parol ({html.escape(action['summary'].split(' — ')[0])}):\n"
                f"<tg-spoiler>{html.escape(secret)}</tg-spoiler>\n"
                f"Birinchi kirishda almashtiring. Bu xabar {SECRET_DM_TTL // 60} daqiqadan keyin o'chadi.")
        msg = await self.tg.call("sendMessage", chat_id=target, text=text, parse_mode="HTML", protect_content=True)
        self.pending_deletes.append((time.time() + SECRET_DM_TTL, target, msg["message_id"]))
        self.store.audit("secret_delivered_privately", action["id"], to="employee" if target != approver_id else "approver")
        return "xodimga" if target != approver_id else "sizga shaxsiy xabarda"

    async def on_callback(self, query: dict[str, Any]) -> None:
        data = query.get("data") or ""
        user_id = int(query["from"]["id"])
        if ":" not in data:
            return
        kind, action_id = data.split(":", 1)
        decision = self.store.decide(action_id, user_id, approve=(kind == "ap"))
        if not decision["ok"]:
            text = {"not_hr_manager": "Ruxsat yo'q: faqat HR manager tasdiqlaydi."}.get(
                decision["reason"], f"Bajarilmadi: {decision['reason']}")
            await self.tg.call("answerCallbackQuery", callback_query_id=query["id"], text=text, show_alert=True)
            return
        if kind != "ap":
            await self.tg.call("answerCallbackQuery", callback_query_id=query["id"], text="Rad etildi")
            await self._edit_all(action_id, "❌ Rad etildi — backendga yozilmadi.")
            return
        await self.tg.call("answerCallbackQuery", callback_query_id=query["id"], text="Tasdiqlandi, bajarilmoqda…")
        result = await execute_approved(self.store, self.api, action_id)
        footer = f"✅ Tasdiqlandi va bajarildi: {html.escape(str(result.get('message')))}" if result.get("success") \
            else f"⚠️ Tasdiqlandi, lekin backend xato berdi: {html.escape(str(result.get('message')))}"
        if result.get("success"):
            action = self.store.get(action_id)
            where = await self.deliver_secret(action, user_id)
            if where:
                footer += f"\nVaqtinchalik parol {where} yuborildi (bu yerda ko'rsatilmaydi)."
        await self._edit_all(action_id, footer)

    async def sweep(self) -> None:
        for action_id in self.store.expire_due():
            await self._edit_all(action_id, "⌛ Muddati o'tdi — backendga yozilmadi.")
        now = time.time()
        due = [d for d in self.pending_deletes if d[0] <= now]
        self.pending_deletes = [d for d in self.pending_deletes if d[0] > now]
        for _, chat_id, message_id in due:
            try:
                await self.tg.call("deleteMessage", chat_id=chat_id, message_id=message_id)
            except Exception as exc:
                log.warning("delete secret message failed: %s", exc)

    async def run(self) -> None:
        offset = 0
        while True:
            await self.notify_new()
            await self.sweep()
            try:
                updates = await self.tg.call("getUpdates", offset=offset, timeout=3, allowed_updates=["callback_query"])
            except Exception as exc:
                log.warning("getUpdates failed: %s", exc)
                await asyncio.sleep(3)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                if "callback_query" in update:
                    await self.on_callback(update["callback_query"])


async def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("MARS_APPROVAL_BOT_TOKEN", "").strip()
    if not token or not manager_ids():
        raise SystemExit("MARS_APPROVAL_BOT_TOKEN and MARS_HR_MANAGER_TELEGRAM_IDS are required")
    settings = profile_settings()
    api = LMSClient(settings.get("MARS_API_URL") or os.environ.get("MARS_API_URL", ""))
    login = await api.login(settings.get("MARS_PHONE") or settings.get("MARS_EMAIL", ""), settings.get("MARS_PASSWORD", ""),
                            settings.get("MARS_ROLE"))
    if not login["success"]:
        raise SystemExit(f"service login failed: {login['message']}")
    log.info("approval bot started: %d HR manager(s)", len(manager_ids()))
    await ApprovalBot(BotAPI(token), ApprovalStore(), api).run()


if __name__ == "__main__":
    asyncio.run(main())
