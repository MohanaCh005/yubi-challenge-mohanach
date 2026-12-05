"""Generic rule engine: evaluates policies/rules.yaml over a call's event stream."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

import yaml

from .models import Call, Event, Severity, Speaker, Violation


@dataclass(frozen=True)
class _Ctx:
    call: Call
    events: tuple[Event, ...]        # sorted by turn index
    agent_turns: tuple[int, ...]     # turn indices spoken by the agent, in order
    agent_ordinal: dict              # turn idx -> 1-based agent-turn number


def _build_ctx(call: Call, events) -> _Ctx:
    turns = sorted(call.turns, key=lambda t: t.idx)
    agent_turns = tuple(t.idx for t in turns if t.speaker == Speaker.AGENT)
    ordinal = {idx: n for n, idx in enumerate(agent_turns, 1)}
    return _Ctx(call, tuple(sorted(events, key=lambda e: e.turn_idx)), agent_turns, ordinal)


@dataclass(frozen=True)
class _Base:
    id: str
    name: str
    severity: Severity

    def _v(self, turn_idx: Optional[int], evidence: str) -> Violation:
        return Violation(self.id, self.severity, turn_idx, evidence, "rule")

    @property
    def referenced_events(self) -> set[str]:
        return set()


@dataclass(frozen=True)
class _Precedence(_Base):
    trigger: str
    requires: str

    @property
    def referenced_events(self):
        return {self.trigger, self.requires}

    def check(self, ctx: _Ctx) -> Optional[Violation]:
        first_req = min((e.turn_idx for e in ctx.events if e.name == self.requires),
                        default=None)
        for e in ctx.events:
            if e.name == self.trigger and (first_req is None or first_req > e.turn_idx):
                return self._v(e.turn_idx,
                               f"{self.trigger} without prior {self.requires}: {e.evidence}")
        return None


@dataclass(frozen=True)
class _Deadline(_Base):
    required: str
    within: int

    @property
    def referenced_events(self):
        return {self.required}

    def check(self, ctx: _Ctx) -> Optional[Violation]:
        if not ctx.agent_turns:          # agent never spoke: nothing to judge
            return None
        for e in ctx.events:
            if e.name == self.required and ctx.agent_ordinal.get(e.turn_idx, 10**9) <= self.within:
                return None
        return self._v(None, f"no {self.required} within first {self.within} agent turns")


@dataclass(frozen=True)
class _Reaction(_Base):
    trigger: str
    forbidden: tuple = ()
    required: Optional[str] = None
    within: Optional[int] = None

    @property
    def referenced_events(self):
        return {self.trigger, *self.forbidden} | ({self.required} if self.required else set())

    def check(self, ctx: _Ctx) -> Optional[Violation]:
        for trig in (e for e in ctx.events if e.name == self.trigger):
            window = [i for i in ctx.agent_turns if i > trig.turn_idx]
            if self.within is not None:
                window = window[: self.within]
            in_window = set(window)
            for e in ctx.events:
                if e.turn_idx in in_window and e.name in self.forbidden:
                    return self._v(e.turn_idx,
                                   f"{e.name} after {self.trigger} (turn {trig.turn_idx}): {e.evidence}")
            # "required" is only judged once the whole window has played out.
            if (self.required and self.within is not None and len(window) >= self.within
                    and not any(e.name == self.required and e.turn_idx in in_window
                                for e in ctx.events)):
                return self._v(trig.turn_idx,
                               f"no {self.required} within {self.within} agent turns "
                               f"of {self.trigger}")
        return None


@dataclass(frozen=True)
class _Forbidden(_Base):
    events: tuple

    @property
    def referenced_events(self):
        return set(self.events)

    def check(self, ctx: _Ctx) -> Optional[Violation]:
        for e in ctx.events:
            if e.name in self.events:
                return self._v(e.turn_idx, f"{e.name}: {e.evidence}")
        return None


@dataclass(frozen=True)
class _CallHours(_Base):
    start_hour: int
    end_hour: int

    def check(self, ctx: _Ctx) -> Optional[Violation]:
        try:
            tz = ZoneInfo(ctx.call.customer_tz)
            dt = datetime.fromisoformat(ctx.call.start_time)
            local = dt.astimezone(tz) if dt.tzinfo else dt.replace(tzinfo=tz)
        except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
            # Fail closed: a call whose local time cannot be established is flagged.
            return self._v(None, f"cannot determine local call time ({type(exc).__name__})")
        if self.start_hour <= local.hour < self.end_hour:
            return None
        return self._v(None, f"call started {local:%H:%M} local time ({ctx.call.customer_tz}); "
                             f"allowed {self.start_hour:02d}:00-{self.end_hour:02d}:00")


def _need(spec: dict, *keys: str):
    missing = [k for k in keys if k not in spec]
    if missing:
        raise ValueError(f"rule {spec.get('id')!r}: missing {missing}")
    return [spec[k] for k in keys]


def _positive_int(value, rule_id: str, key: str) -> int:
    n = int(value)
    if n < 1:
        raise ValueError(f"rule {rule_id!r}: {key} must be >= 1")
    return n


def _build_rule(spec: dict):
    rid, name, sev, typ = _need(spec, "id", "name", "severity", "type")
    base = (rid, name, Severity(sev))
    if typ == "precedence":
        trigger, requires = _need(spec, "trigger_event", "requires_prior")
        return _Precedence(*base, trigger, requires)
    if typ == "deadline":
        required, within = _need(spec, "required_event", "within_agent_turns")
        return _Deadline(*base, required, _positive_int(within, rid, "within_agent_turns"))
    if typ == "reaction":
        (trigger,) = _need(spec, "trigger_event")
        forbidden = tuple(spec.get("forbidden_in_window", ()))
        required = spec.get("required_event")
        within = spec.get("within_agent_turns")
        if not forbidden and not required:
            raise ValueError(f"rule {rid!r}: needs forbidden_in_window or required_event")
        if required and within is None:
            raise ValueError(f"rule {rid!r}: required_event needs within_agent_turns")
        if within is not None:
            within = _positive_int(within, rid, "within_agent_turns")
        return _Reaction(*base, trigger, forbidden, required, within)
    if typ == "forbidden":
        (events,) = _need(spec, "events")
        return _Forbidden(*base, tuple(events))
    if typ == "call_hours":
        start, end = _need(spec, "start_hour", "end_hour")
        if not (0 <= int(start) < int(end) <= 24):
            raise ValueError(f"rule {rid!r}: need 0 <= start_hour < end_hour <= 24")
        return _CallHours(*base, int(start), int(end))
    raise ValueError(f"rule {rid!r}: unknown type {typ!r}")


class RuleEngine:
    def __init__(self, spec: dict):
        self.rules = tuple(_build_rule(r) for r in spec.get("rules", []))
        ids = [r.id for r in self.rules]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate rule ids in policy file")

    @classmethod
    def from_yaml(cls, path: str | Path) -> "RuleEngine":
        with open(path, encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    @property
    def referenced_events(self) -> set[str]:
        return set().union(*(r.referenced_events for r in self.rules)) if self.rules else set()

    def evaluate(self, call: Call, events) -> list[Violation]:
        ctx = _build_ctx(call, events)
        return [v for r in self.rules if (v := r.check(ctx)) is not None]