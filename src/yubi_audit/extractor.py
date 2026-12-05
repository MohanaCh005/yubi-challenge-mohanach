"""Turns call transcripts into event streams, driven by policies/events.yaml."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

from .checks import luhn_valid
from .models import Call, Event, Speaker, Turn
from .normalize import find_digit_runs, normalize

_SPEAKERS = {"AGENT": Speaker.AGENT, "CUSTOMER": Speaker.CUSTOMER, "ANY": None}


def _speaker(name: str, where: str) -> Optional[Speaker]:
    if name not in _SPEAKERS:
        raise ValueError(f"{where}: speaker must be AGENT, CUSTOMER or ANY, got {name!r}")
    return _SPEAKERS[name]


def _compile(patterns) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(p) for p in (patterns or []))


@dataclass(frozen=True)
class _PatternEvent:
    name: str
    speaker: Optional[Speaker]
    any_of: tuple
    all_of: tuple
    none_of: tuple

    def match(self, text: str) -> Optional[str]:
        """Returns the matched snippet (evidence) or None."""
        if any(p.search(text) for p in self.none_of):
            return None
        evidence = None
        if self.any_of:
            for p in self.any_of:
                m = p.search(text)
                if m:
                    evidence = m.group(0)
                    break
            if evidence is None:
                return None
        for p in self.all_of:
            m = p.search(text)
            if not m:
                return None
            evidence = evidence or m.group(0)
        return evidence


def _gap(a0: int, a1: int, b0: int, b1: int) -> int:
    if b0 >= a1:
        return b0 - a1
    if a0 >= b1:
        return a0 - b1
    return 0


def _redact(digits: str, reveal_last: int) -> str:
    keep = min(reveal_last, len(digits))
    return "*" * (len(digits) - keep) + digits[len(digits) - keep:]


@dataclass(frozen=True)
class _DigitDetector:
    name: str
    speaker: Optional[Speaker]
    min_digits: int
    max_digits: int
    luhn: bool
    window: int
    ctx_any: tuple
    ctx_none: tuple
    reveal_last: int

    def match(self, text: str) -> Optional[str]:
        if any(p.search(text) for p in self.ctx_none):
            return None
        ctx = [m for p in self.ctx_any for m in p.finditer(text)]
        if self.ctx_any and not ctx:
            return None
        for start, end, digits in find_digit_runs(text):
            if not (self.min_digits <= len(digits) <= self.max_digits):
                continue
            if self.luhn and not luhn_valid(digits):
                continue
            if ctx and not any(
                _gap(m.start(), m.end(), start, end) <= self.window for m in ctx
            ):
                continue
            # Never copy raw card numbers / OTPs into our own output.
            return _redact(digits, self.reveal_last)
        return None


class EventExtractor:
    def __init__(self, spec: dict):
        self._patterns: list[_PatternEvent] = []
        self._detectors: list[_DigitDetector] = []
        for e in spec.get("events", []):
            if not (e.get("any_of") or e.get("all_of")):
                raise ValueError(f"event {e.get('name')!r} needs any_of or all_of")
            self._patterns.append(_PatternEvent(
                e["name"], _speaker(e.get("speaker", "ANY"), e["name"]),
                _compile(e.get("any_of")), _compile(e.get("all_of")),
                _compile(e.get("none_of")),
            ))
        for d in spec.get("digit_detectors", []):
            self._detectors.append(_DigitDetector(
                d["name"], _speaker(d.get("speaker", "ANY"), d["name"]),
                int(d["min_digits"]), int(d["max_digits"]),
                bool(d.get("luhn", False)), int(d.get("context_window", 0)),
                _compile(d.get("context_any_of")), _compile(d.get("context_none_of")),
                int(d.get("reveal_last", 0)),
            ))

    @classmethod
    def from_yaml(cls, path: str | Path) -> "EventExtractor":
        with open(path, encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    @property
    def event_names(self) -> set[str]:
        return {p.name for p in self._patterns} | {d.name for d in self._detectors}

    def extract_turn(self, turn: Turn) -> list[Event]:
        text = normalize(turn.text)
        events = []
        for spec in (*self._patterns, *self._detectors):
            if spec.speaker is not None and spec.speaker != turn.speaker:
                continue
            evidence = spec.match(text)
            if evidence is not None:
                events.append(Event(spec.name, turn.idx, turn.speaker, evidence))
        return events

    def extract(self, call: Call) -> list[Event]:
        """Events in turn order. Sorting by idx makes shuffled input harmless."""
        events = []
        for turn in sorted(call.turns, key=lambda t: t.idx):
            events.extend(self.extract_turn(turn))
        return events