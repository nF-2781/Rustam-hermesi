"""Mars AI OS — Kanban orqali agent→agent topshiriq (band 16).

A2A konvert `graph.py` dan o'tadi, holati `task_store.py` da yoziladi, keyin
qabul qiluvchi agent uchun **haqiqiy Kanban vazifasi** ochiladi. Agent uni
claim qiladi va yopadi — shu bilan topshiriq yo'qolmaydi va kim bajargani
Kanban tarixida qoladi.

Ishlatish::

    from kanban_bridge import KanbanBridge
    bridge = KanbanBridge(graph, store, "kanban.db")
    report = bridge.run_chain("group-launch")
    bridge.close()
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Optional

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "hermes-agent"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "digital-org" / "state"))

from graph import GraphOrchestrator  # noqa: E402
from task_store import TaskStore  # noqa: E402

PRIORITY_MAP = {"low": 0, "normal": 1, "high": 2, "critical": 3}


class KanbanBridge:
    def __init__(self, graph: GraphOrchestrator, store: TaskStore, db_path: str | Path) -> None:
        from hermes_cli import kanban_db

        self._kb = kanban_db
        self.graph = graph
        self.store = store
        self.db_path = Path(db_path)
        self._kb.init_db(self.db_path)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row

    # --- bitta qadam ----------------------------------------------------
    def handoff(self, envelope: dict) -> dict:
        """Konvertni tekshiradi, holat yozadi va Kanban vazifasi ochadi."""
        result = self.graph.dispatch(envelope, self.store)
        task = result["task"]
        title = f"[A2A] {envelope['event_type']}: {envelope['from_agent']} → {envelope['to_agent']}"
        body = json.dumps(
            {
                "a2a_task_id": task["task_id"],
                "event_type": envelope["event_type"],
                "summary": envelope["payload"].get("summary"),
                "next_step": envelope["payload"].get("next_step"),
                "requires_approval": result["approval"],
                "sources": (envelope.get("context") or {}).get("sources", []),
            },
            ensure_ascii=False,
            indent=2,
        )
        card = self._kb.create_task(
            self.conn,
            title=title,
            body=body,
            assignee=envelope["to_agent"],
            created_by=envelope["from_agent"],
            priority=PRIORITY_MAP.get(envelope["priority"], 1),
            initial_status="running",
        )
        return {"a2a_task_id": task["task_id"], "kanban_id": card, "approval": result["approval"]}

    # --- agent ishi -----------------------------------------------------
    def work(self, kanban_id: str, agent: str, *, note: str = "") -> dict:
        """Qabul qiluvchi agent: Kanban vazifasini oladi va yopadi."""
        row = self._kb.get_task(self.conn, kanban_id)
        if row is None:
            raise RuntimeError(f"Kanban vazifasi topilmadi: {kanban_id}")
        if row.assignee != agent:
            raise RuntimeError(f"vazifa boshqa agentda: {row.assignee} != {agent}")
        if row.status == "ready":
            self._kb.claim_task(self.conn, kanban_id, claimer=agent)
        self._kb.complete_task(self.conn, kanban_id, result=note or f"{agent} bajardi")
        row = self._kb.get_task(self.conn, kanban_id)
        return {"kanban_id": kanban_id, "status": row.status, "assignee": row.assignee}

    def run_chain(self, name: str, *, execute: bool = True) -> dict:
        """Zanjirni boshdan oxir yurgizadi: konvert → holat → Kanban → bajarish."""
        steps = self.graph.chain(name)
        chain_task_id = None
        report: list[dict] = []
        for index, step in enumerate(steps, start=1):
            envelope = self.graph.envelope(
                from_agent=step["from"],
                to_agent=step["to"],
                event_type=step["event_type"],
                summary=f"{name} zanjiri, {index}-qadam: {step['event_type']}",
                payload={"chain_task_id": chain_task_id, "step": index},
                sources=[{"endpoint": "/a2a/chain", "period": None, "tool": "graph.py"}],
            )
            chain_task_id = chain_task_id or envelope["task_id"]
            handoff = self.handoff(envelope)
            self.store.transition(handoff["a2a_task_id"], "running", actor=step["to"], note="Kanban vazifasi ochildi")
            done = self.work(handoff["kanban_id"], step["to"], note=f"{step['event_type']} bajarildi") if execute else None
            if execute:
                self.store.transition(handoff["a2a_task_id"], "done", actor=step["to"], note="Kanban da yopildi")
            report.append(
                {
                    "step": index,
                    "event_type": step["event_type"],
                    "from": step["from"],
                    "to": step["to"],
                    "a2a_task_id": handoff["a2a_task_id"],
                    "kanban_id": handoff["kanban_id"],
                    "kanban_status": (done or {}).get("status"),
                    "a2a_status": self.store.get(handoff["a2a_task_id"])["status"],
                }
            )
        return {"chain": name, "task_id": chain_task_id, "steps": report}

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    chain = sys.argv[1] if len(sys.argv) > 1 else "group-launch"
    db = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / "kanban.db")
    state_db = sys.argv[3] if len(sys.argv) > 3 else str(ROOT / "digital-org" / "state" / "tasks.db")

    graph = GraphOrchestrator()
    store = TaskStore(state_db)
    bridge = KanbanBridge(graph, store, db)
    try:
        print(json.dumps(bridge.run_chain(chain), ensure_ascii=False, indent=2))
    finally:
        bridge.close()
        store.close()
