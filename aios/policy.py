"""Trusted local policy for the new-group pilot."""

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime
from types import MappingProxyType


@dataclass(frozen=True)
class Step:
    profile: str
    role: str
    parents: tuple[str, ...]
    outcomes: tuple[str, ...]
    tools: tuple[str, ...]


STEPS = MappingProxyType({
    "demand": Step("mars-cmo", "cmo", (), ("demand-supported", "insufficient-evidence"),
                   ("pilot_demand_snapshot",)),
    "rooms": Step("mars-coo", "coo", ("demand",), ("rooms-available", "insufficient-evidence"),
                  ("pilot_room_capacity",)),
    "staffing": Step("mars-hr", "hr", ("demand",), ("staffing-available", "insufficient-evidence"),
                     ("pilot_mentor_capacity",)),
    "decision": Step("mars-ceo", "ceo", ("demand", "rooms", "staffing"),
                     ("propose-group", "defer"), ()),
})

PURPOSE = "new-group-feasibility"
POLICY_VERSION = 1
SLOT_ENDPOINT = "/api/branch/group-slot-availability"
SLOT_REASONS = frozenset({"slot-not-in-future", "no-current-slot-confirmation",
                          "slot-resources-unverified", "slot-endpoint-unavailable"})
SUPPORTIVE_OUTCOMES = MappingProxyType({
    "demand": "demand-supported", "rooms": "rooms-available", "staffing": "staffing-available",
})


@dataclass(frozen=True)
class Selection:
    direction: str
    date: str
    start: str
    end: str
    threshold: int

    def __post_init__(self):
        if (not isinstance(self.direction, str) or not 1 <= len(self.direction) <= 80
                or not self.direction.isprintable() or self.direction != self.direction.strip()):
            raise ValueError("Provide the exact LMS direction label")
        if date.fromisoformat(self.date).isoformat() != self.date:
            raise ValueError("Use YYYY-MM-DD for the Asia/Tashkent slot date")
        clock = r"(?:[01][0-9]|2[0-3]):[0-5][0-9]"
        if not all(re.fullmatch(clock, value) for value in (self.start, self.end)) or self.start >= self.end:
            raise ValueError("Use an increasing same-day HH:MM window in Asia/Tashkent")
        if type(self.threshold) is not int or not 1 <= self.threshold <= 1000:
            raise ValueError("Demand threshold must be between 1 and 1000")


@dataclass(frozen=True)
class Scope:
    tenant: str
    branch: str
    workflow: str
    purpose: str = PURPOSE
    selection: Selection | None = None
    verify_availability: bool = False

    def selection_spec(self):
        return asdict(self.selection) if self.selection else None


def decision(scope, parents, *, evaluated_at=None):
    selection = scope.selection_spec()
    gaps = {}
    for step, expected in SUPPORTIVE_OUTCOMES.items():
        proof = parents.get(step, {})
        if (selection is None or proof.get("selection") != selection
                or proof.get("mcp_read_verified") is not True or proof.get("assessment") != expected):
            gaps[step] = proof.get("reason", "verified-scoped-evidence-required")
    result = {"gaps": gaps, "selection": selection}
    if scope.verify_availability:
        when = datetime.now().timestamp() if evaluated_at is None else evaluated_at
        result["evaluated_at"] = when
        for step in ("rooms", "staffing"):
            if step not in gaps and expiry_timestamp(parents[step]["availability"], scope.selection) <= when:
                gaps[step] = "slot-confirmation-expired"
        if not {"rooms", "staffing"} & gaps.keys() and parents["rooms"]["availability"] != parents["staffing"]["availability"]:
            gaps.update(rooms="slot-confirmation-changed", staffing="slot-confirmation-changed")
    return ("defer" if gaps else "propose-group"), result


def expiry_timestamp(availability, selection):
    value = availability.get("valid_until", "")
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?Z", value):
        raise ValueError("Malformed slot confirmation expiration")
    expires = datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    latest = datetime.fromisoformat(f"{selection.date}T{selection.start}:00+05:00").timestamp()
    if expires > latest:
        raise ValueError("Slot confirmation expires after slot start")
    return expires


def assess_availability(step, selection, availability):
    if isinstance(availability, dict) and set(availability) == {"reason"}:
        if availability["reason"] in SLOT_REASONS:
            return "insufficient-evidence", availability["reason"]
    if (not isinstance(availability, dict) or set(availability) != {"confirmation", "valid_until"}
            or not isinstance(availability["confirmation"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", availability["confirmation"])):
        raise ValueError("Malformed slot confirmation")
    expiry_timestamp(availability, selection)
    return SUPPORTIVE_OUTCOMES[step], "dated-slot-confirmed"


def assess_scoped(step, selection, metrics):
    if step == "demand":
        count = metrics.get("direction_waiting_count")
        if count is None:
            return "insufficient-evidence", "direction-not-in-demand-statistics"
        if count >= selection.threshold:
            return "demand-supported", "direction-threshold-met"
        return "insufficient-evidence", "direction-below-threshold"
    reason = ("dated-room-availability-unverified" if step == "rooms"
              else "dated-qualified-mentor-availability-unverified")
    return "insufficient-evidence", reason


@dataclass(frozen=True)
class Principal:
    identifier: str
    role: str
    scope: Scope


def authorize(principal, action, step_name, scope, *, tool=None, source=None):
    """Use only principals established by the trusted caller, never card text."""
    step = STEPS.get(step_name)
    if step is None or principal.scope != scope or scope.purpose != PURPOSE:
        raise PermissionError("Pilot scope mismatch")
    if action in {"submit", "record"} and principal.role == "operator":
        return
    if principal.identifier == step.profile and principal.role == step.role:
        if action == "read_mcp" and tool in step.tools:
            return
        if action == "receive" and source in step.parents:
            return
    raise PermissionError("Pilot action denied")
