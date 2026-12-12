"""TEST-only Telegram publication gateway.

Design rules:
- One explicit TEST chat. A chat is accepted only when it is allow-listed and
  the chat title contains "TEST". Everything else is blocked before sending.
- No token or chat id is invented. Missing configuration means "no send".
- Every Telegram failure is mapped to a stable error code for the agent.
- The mock transport exists only for offline tests and evidence runs; it is
  always reported as `mock`, never as a real publication.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import httpx


class TelegramConfig:
    def __init__(self, token: str | None, test_chat_id: str | None, allowed: set[str],
                 blocked: set[str], transport: str, api_base: str = "https://api.telegram.org",
                 timeout: float = 10.0):
        self.token = token
        self.test_chat_id = test_chat_id
        self.allowed = allowed
        self.blocked = blocked
        self.transport = transport
        self.api_base = api_base
        self.timeout = timeout

    @classmethod
    def from_env(cls, env: dict | None = None) -> "TelegramConfig":
        env = env if env is not None else os.environ
        def ids(name: str) -> set[str]:
            raw = env.get(name, "")
            return {part.strip() for part in raw.split(",") if part.strip()}
        test_chat = (env.get("MARS_TG_TEST_CHAT_ID") or "").strip() or None
        allowed = ids("MARS_TG_ALLOWED_TEST_CHATS")
        if test_chat:
            allowed.add(test_chat)
        transport = (env.get("MARS_TG_TRANSPORT") or "http").strip().lower()
        return cls(
            token=(env.get("MARS_TG_BOT_TOKEN") or "").strip() or None,
            test_chat_id=test_chat,
            allowed=allowed,
            blocked=ids("MARS_TG_BLOCKED_CHATS"),
            transport=transport,
            api_base=(env.get("MARS_TG_API_BASE") or "https://api.telegram.org").rstrip("/"),
            timeout=float(env.get("MARS_TG_TIMEOUT") or 10),
        )

    @property
    def configured(self) -> bool:
        return bool(self.token and self.test_chat_id)

    def missing(self) -> list[str]:
        missing = []
        if not self.token:
            missing.append("MARS_TG_BOT_TOKEN")
        if not self.test_chat_id:
            missing.append("MARS_TG_TEST_CHAT_ID")
        return missing


class MockTransport:
    """Offline transport. Records calls; never touches the network."""

    kind = "mock"

    def __init__(self, title: str = "MARS HR TEST group (mock)", fail_with: dict | None = None):
        self.title = title
        self.fail_with = fail_with or {}
        self.calls: list[dict] = []
        self._message_id = 900

    def get_chat(self, chat_id: str) -> tuple[int, dict]:
        self.calls.append({"method": "getChat", "chat_id": chat_id})
        if "getChat" in self.fail_with:
            return self.fail_with["getChat"], {"description": "mock getChat failure"}
        return 200, {"ok": True, "result": {"id": int(chat_id) if chat_id.lstrip("-").isdigit() else chat_id,
                                            "title": self.title, "type": "supergroup"}}

    def send_message(self, chat_id: str, text: str) -> tuple[int, dict]:
        self.calls.append({"method": "sendMessage", "chat_id": chat_id, "chars": len(text)})
        if "sendMessage" in self.fail_with:
            return self.fail_with["sendMessage"], {"description": "mock sendMessage failure"}
        self._message_id += 1
        return 200, {"ok": True, "result": {"message_id": self._message_id, "date": 1765500000,
                                            "chat": {"id": chat_id}}}


class HttpTransport:
    """Real Telegram Bot API. Used only when a token exists."""

    kind = "http"

    def __init__(self, config: TelegramConfig):
        self.config = config
        self.client = httpx.Client(timeout=config.timeout)

    def _call(self, method: str, payload: dict) -> tuple[int, dict]:
        url = f"{self.config.api_base}/bot{self.config.token}/{method}"
        try:
            reply = self.client.post(url, json=payload)
        except httpx.TimeoutException:
            return 0, {"description": "timeout"}
        except httpx.HTTPError as exc:
            return 0, {"description": f"network error: {type(exc).__name__}"}
        try:
            body = reply.json()
        except ValueError:
            body = {"description": "invalid JSON reply"}
        return reply.status_code, body

    def get_chat(self, chat_id: str) -> tuple[int, dict]:
        return self._call("getChat", {"chat_id": chat_id})

    def send_message(self, chat_id: str, text: str) -> tuple[int, dict]:
        return self._call("sendMessage", {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
            "allow_sending_without_reply": True,
        })


ERROR_MAP = {
    400: ("INVALID_GROUP_ID", "Telegram guruh ID noto'g'ri yoki guruh topilmadi."),
    401: ("BOT_TOKEN_INVALID", "Bot tokeni qabul qilinmadi (401)."),
    403: ("BOT_PERMISSION_DENIED", "Botda guruhga yozish ruxsati yo'q (403)."),
    429: ("RATE_LIMITED", "Telegram cheklovi (429). Keyinroq qayta urinib ko'ring."),
    0: ("NETWORK_TIMEOUT", "Telegram bilan aloqa uzildi."),
}


def _failure(code: str, message: str, **extra) -> dict:
    return {"success": False, "status_code": 400, "code": code, "message": message,
            "publication": None, **extra}


def build_text(announcements: dict) -> str:
    return announcements["uz"]["text"] + "\n\n— — —\n\n" + announcements["ru"]["text"]


class Publisher:
    def __init__(self, config: TelegramConfig, transport=None):
        self.config = config
        if transport is not None:
            self.transport = transport
        elif config.transport == "mock":
            self.transport = MockTransport()
        else:
            self.transport = HttpTransport(config)

    # ------------------------------------------------------------------
    def publish(self, card: dict, chat_id: str | None = None, now: str | None = None) -> dict:
        announcements = card.get("announcements") or {}
        target = str(chat_id or self.config.test_chat_id or "")
        version = announcements.get("version") or 1
        if target:
            key = f"{card['vacancy_id']}|{target}|{version}"
            for item in card.get("publications") or []:
                if item.get("dedupe_key") == key or (
                        item.get("chat_id") == target and item.get("version", version) == version):
                    return _failure("DUPLICATE_PUBLICATION",
                                    "Bu vakansiya shu guruhga allaqachon yuborilgan.",
                                    existing=item)

        if card.get("status") != "ANNOUNCEMENT_READY":
            return _failure("INVALID_STATUS",
                            f"Vakansiya holati `{card.get('status')}`. Faqat ANNOUNCEMENT_READY holatda e'lon qilinadi.")
        if not announcements.get("uz") or not announcements.get("ru"):
            return _failure("ANNOUNCEMENTS_MISSING", "O'zbekcha va ruscha e'lon tayyor emas.")
        if not (announcements.get("fact_check") or {}).get("consistent"):
            return _failure("FACT_CHECK_REQUIRED", "Ikki til faktlari tekshirilmagan.")

        if not self.config.configured:
            return _failure("CONFIG_MISSING",
                            "Telegram konfiguratsiyasi yo'q: " + ", ".join(self.config.missing()),
                            missing=self.config.missing())

        if target in self.config.blocked:
            return _failure("PRODUCTION_CHAT_BLOCKED", f"`{target}` bloklangan guruh. Yuborilmadi.")
        if target not in self.config.allowed:
            return _failure("CHAT_NOT_ALLOWLISTED",
                            f"`{target}` ruxsat etilgan TEST guruhlar ro'yxatida yo'q. Yuborilmadi.")

        status, body = self.transport.get_chat(target)
        if status != 200:
            code, message = ERROR_MAP.get(status, ("TELEGRAM_API_ERROR", f"Telegram API xatosi ({status})."))
            return _failure(code, message, telegram_status=status,
                            description=body.get("description"))
        title = str(((body.get("result") or {}).get("title")) or "")
        if "TEST" not in title.upper():
            return _failure("PRODUCTION_CHAT_BLOCKED",
                            f"Guruh nomida TEST belgisi yo'q (`{title or 'nomsiz'}`). Yuborilmadi.")

        key = f"{card['vacancy_id']}|{target}|{(announcements.get('version') or 1)}"
        for item in card.get("publications") or []:
            if item.get("dedupe_key") == key:
                return _failure("DUPLICATE_PUBLICATION",
                                "Bu vakansiya shu guruhga allaqachon yuborilgan.",
                                existing=item)

        text = build_text(announcements)
        stamp = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
        status, body = self.transport.send_message(target, text)
        if status != 200:
            code, message = ERROR_MAP.get(status, ("TELEGRAM_API_ERROR", f"Telegram API xatosi ({status})."))
            extra = {"telegram_status": status, "description": body.get("description")}
            if status == 429:
                extra["retry_after"] = (body.get("parameters") or {}).get("retry_after")
            return _failure(code, message, **extra)

        result = body.get("result") or {}
        publication = {
            "publication_id": f"PUB-{card['vacancy_id']}-{len(card.get('publications') or []) + 1}",
            "vacancy_id": card["vacancy_id"],
            "chat_id": target,
            "chat_title": title,
            "message_id": result.get("message_id"),
            "published_at": stamp,
            "status": "PUBLISHED",
            "transport": self.transport.kind,
            "real_publication": self.transport.kind == "http",
            "dedupe_key": key,
            "languages": ["uz", "ru"],
            "version": version,
            "characters": len(text),
        }
        return {"success": True, "status_code": 200, "code": "PUBLISHED",
                "message": f"E'lon yuborildi: message_id={publication['message_id']}",
                "publication": publication}
