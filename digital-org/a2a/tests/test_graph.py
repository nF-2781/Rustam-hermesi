"""Graph orchestration va Kanban ko'prigi testlari (tarmoqsiz).

pytest bilan: `pytest digital-org/a2a/tests -q`
pytest bo'lmasa: `python digital-org/a2a/tests/test_graph.py`
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2] / "state"))

from graph import GraphOrchestrator, RouteError  # noqa: E402
from task_store import TaskStore  # noqa: E402


def _graph() -> GraphOrchestrator:
    return GraphOrchestrator()


def test_config_loads():
    g = _graph()
    info = g.describe()
    assert info["agents"] == 11
    assert info["routes"] > 30
    assert set(info["chains"]) == {"group-launch", "attendance-payroll", "churn-rescue", "substitution"}


def test_allowed_route():
    g = _graph()
    route = g.route("academic-manager", "branch-manager", "GROUP_LAUNCH_ORDER")
    assert route["priority"] == "high"


def test_missing_route_rejected():
    g = _graph()
    try:
        g.route("tutor-intern", "finance-payroll", "PAYMENT_DUE")
    except RouteError as exc:
        assert "yo'l yo'q" in str(exc)
    else:
        raise AssertionError("yo'lsiz xabar o'tib ketdi")


def test_self_send_rejected():
    g = _graph()
    try:
        g.route("branch-manager", "branch-manager", "GROUP_LAUNCHED")
    except RouteError:
        pass
    else:
        raise AssertionError("agent o'ziga xabar yubordi")


def test_wildcard_route():
    g = _graph()
    assert g.route("tutor-intern", "orchestrator", "RISK_ALERT")["to"] == "orchestrator"


def test_validate_requires_summary():
    g = _graph()
    envelope = g.envelope(
        from_agent="academic-manager",
        to_agent="branch-manager",
        event_type="GROUP_LAUNCH_ORDER",
        summary="",
    )
    assert any("payload.summary" in e for e in g.validate(envelope))


def test_envelope_is_valid():
    g = _graph()
    envelope = g.envelope(
        from_agent="academic-manager",
        to_agent="branch-manager",
        event_type="GROUP_LAUNCH_ORDER",
        summary="Frontend-106: waitlist 12",
        payload={"ids": ["wl_101"], "numbers": {"waitlist": 12}},
    )
    assert g.validate(envelope) == []
    assert envelope["priority"] == "high"
    assert envelope["expires_at"] > envelope["created_at"]


def test_dispatch_writes_state():
    g = _graph()
    store = TaskStore(":memory:")
    envelope = g.envelope(
        from_agent="academic-manager",
        to_agent="branch-manager",
        event_type="GROUP_LAUNCH_ORDER",
        summary="guruh ochish",
    )
    result = g.dispatch(envelope, store)
    assert result["task"]["status"] == "queued"
    assert result["task"]["task_id"] == envelope["task_id"]
    assert store.history(envelope["task_id"])[0]["actor"] == "academic-manager"
    store.close()


def test_approval_route_marks_task():
    g = _graph()
    store = TaskStore(":memory:")
    envelope = g.envelope(
        from_agent="finance-payroll",
        to_agent="human",
        event_type="PAYROLL_DRAFT",
        summary="oylik loyihasi",
    )
    result = g.dispatch(envelope, store)
    assert result["approval"] is True
    assert result["task"]["requires_approval"] is True
    store.close()


def test_chain_steps_are_routable():
    g = _graph()
    for name in g.chains:
        for step in g.chain(name):
            assert g.route(step["from"], step["to"], step["event_type"])


def test_kanban_handoff_end_to_end():
    from kanban_bridge import KanbanBridge

    g = _graph()
    store = TaskStore(":memory:")
    with tempfile.TemporaryDirectory() as tmp:
        bridge = KanbanBridge(g, store, Path(tmp) / "kanban.db")
        try:
            report = bridge.run_chain("group-launch")
            assert len(report["steps"]) == 5
            assert all(step["kanban_status"] == "done" for step in report["steps"])
            assert all(step["a2a_status"] == "done" for step in report["steps"])
            assert len({step["a2a_task_id"] for step in report["steps"]}) == 5
            assert all(step["a2a_task_id"] for step in report["steps"])
        finally:
            bridge.close()
    store.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"OK   {name}")
            except Exception as exc:  # noqa: BLE001
                failed += 1
                print(f"FAIL {name}: {exc}")
    print("ALL GRAPH TESTS PASSED" if not failed else f"{failed} test yiqildi")
    sys.exit(1 if failed else 0)
