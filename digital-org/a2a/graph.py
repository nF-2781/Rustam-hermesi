"""Mars AI OS — Graph orchestration (band 14).

`graph.json` — yagona sozlama: agentlar darajasi va ruxsat etilgan yo'llar.
Har agent→agent xabar shu yo'l bo'yicha tekshiriladi. Yo'l yo'q bo'lsa xabar
rad etiladi va sabab qaytadi (jimgina yo'qolmaydi).

Ishlatish::

    from graph import GraphOrchestrator
    g = GraphOrchestrator("digital-org/a2a/graph.json")
    g.route("academic-manager", "branch-manager", "GROUP_LAUNCH_ORDER")   # -> route dict
    g.validate(envelope)                                                  # -> [] yoki xatolar
    g.dispatch(envelope, store)                                           # -> TaskStore yozuvi
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

DEFAULT_GRAPH = Path(__file__).with_name("graph.json")
REQUIRED_FIELDS = ("task_id", "from_agent", "to_agent", "event_type", "payload", "priority", "created_at")


class RouteError(ValueError):
    """Yo'l yo'q yoki xabar konverti noto'g'ri."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


class GraphOrchestrator:
    def __init__(self, path: str | Path = DEFAULT_GRAPH) -> None:
        self.path = Path(path)
        self.config = json.loads(self.path.read_text(encoding="utf-8"))
        self.nodes: dict[str, dict] = self.config.get("nodes", {})
        self.routes: list[dict] = self.config.get("routes", [])
        self.chains: dict[str, list[dict]] = self.config.get("chains", {})
        limits = self.config.get("limits", {})
        self.max_hops = int(limits.get("max_hops", 4))
        self.ttl_minutes = int(limits.get("ttl_minutes", 15))
        self._check_config()

    # --- sozlama --------------------------------------------------------
    def _check_config(self) -> None:
        for route in self.routes:
            for side in ("from", "to"):
                name = route.get(side)
                if name != "*" and name not in self.nodes:
                    raise RouteError(f"graph.json: noma'lum agent `{name}` ({route.get('event_type')})")
        for name, chain in self.chains.items():
            if len(chain) > self.max_hops:
                raise RouteError(f"graph.json: `{name}` zanjiri {len(chain)} qadam — limit {self.max_hops}")
            for step in chain:
                self.route(step["from"], step["to"], step["event_type"])

    # --- marshrut -------------------------------------------------------
    def route(self, from_agent: str, to_agent: str, event_type: str) -> dict:
        if from_agent == to_agent:
            raise RouteError(f"agent o'ziga xabar yubora olmaydi: {from_agent}")
        for route in self.routes:
            if route.get("event_type") != event_type:
                continue
            if route.get("from") not in (from_agent, "*"):
                continue
            if route.get("to") not in (to_agent, "*"):
                continue
            return route
        raise RouteError(f"yo'l yo'q: {from_agent} → {to_agent} ({event_type})")

    def level(self, agent: str) -> int:
        node = self.nodes.get(agent)
        if node is None:
            raise RouteError(f"noma'lum agent: {agent}")
        return int(node.get("level", 0))

    def reports_to(self, agent: str) -> Optional[str]:
        return (self.nodes.get(agent) or {}).get("reports_to")

    # --- konvert --------------------------------------------------------
    def validate(self, envelope: dict) -> list[str]:
        errors: list[str] = []
        for field in REQUIRED_FIELDS:
            if envelope.get(field) in (None, ""):
                errors.append(f"`{field}` majburiy")
        if errors:
            return errors

        payload = envelope.get("payload")
        if not isinstance(payload, dict) or not str(payload.get("summary") or "").strip():
            errors.append("`payload.summary` majburiy")

        try:
            self.route(envelope["from_agent"], envelope["to_agent"], envelope["event_type"])
        except RouteError as exc:
            errors.append(str(exc))

        if envelope.get("priority") not in {"low", "normal", "high", "critical"}:
            errors.append("`priority`: low | normal | high | critical")

        if envelope.get("status", "queued") not in {"queued", "in_progress", "done", "blocked", "needs_human"}:
            errors.append("`status` noma'lum qiymat")

        guard = envelope.get("guardrails") or {}
        if guard.get("checked") and guard.get("decision") not in {
            "ALLOW", "HUMAN_APPROVAL", "REASON_REQUIRED", "CANCEL_WINDOW",
            "ABAC_BRANCH", "LEGACY_ENDPOINT", "PROMPT_INJECTION", None,
        }:
            errors.append("`guardrails.decision` noma'lum qiymat")
        return errors

    def envelope(
        self,
        *,
        from_agent: str,
        to_agent: str,
        event_type: str,
        summary: str,
        payload: Optional[dict] = None,
        priority: Optional[str] = None,
        task_id: Optional[str] = None,
        sources: Optional[list[dict]] = None,
    ) -> dict:
        route = self.route(from_agent, to_agent, event_type)
        moment = _now()
        body = {"summary": summary}
        body.update(payload or {})
        return {
            "task_id": task_id or str(uuid.uuid4()),
            "from_agent": from_agent,
            "to_agent": to_agent,
            "event_type": event_type,
            "priority": priority or route.get("priority") or "normal",
            "payload": body,
            "context": {"sources": sources or []},
            "status": "queued",
            "created_at": _iso(moment),
            "expires_at": _iso(moment + timedelta(minutes=self.ttl_minutes)),
            "guardrails": {"checked": True, "decision": "ALLOW", "approval_by": None},
        }

    # --- bajarish -------------------------------------------------------
    def dispatch(self, envelope: dict, store: Any) -> dict:
        """Konvertni tekshiradi va TaskStore ga yozadi. Xato bo'lsa RouteError."""
        errors = self.validate(envelope)
        if errors:
            raise RouteError("; ".join(errors))
        route = self.route(envelope["from_agent"], envelope["to_agent"], envelope["event_type"])
        task = store.create(
            event_type=envelope["event_type"],
            from_agent=envelope["from_agent"],
            to_agent=envelope["to_agent"],
            payload=envelope["payload"],
            priority=envelope["priority"],
            ttl_minutes=self.ttl_minutes,
            requires_approval=bool(route.get("approval")),
            task_id=envelope["task_id"],
        )
        return {"task": task, "route": route, "approval": bool(route.get("approval"))}

    def chain(self, name: str) -> list[dict]:
        if name not in self.chains:
            raise RouteError(f"zanjir yo'q: {name}. Bor: {', '.join(sorted(self.chains))}")
        return list(self.chains[name])

    def describe(self) -> dict:
        return {
            "agents": len(self.nodes),
            "routes": len(self.routes),
            "event_types": len({r["event_type"] for r in self.routes}),
            "chains": {name: len(steps) for name, steps in self.chains.items()},
            "max_hops": self.max_hops,
        }


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    graph = GraphOrchestrator(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_GRAPH)
    print(json.dumps(graph.describe(), ensure_ascii=False, indent=2))
