"""Core data models shared by every module in the pipeline."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Speaker(str, Enum):
    AGENT = "AGENT"
    CUSTOMER = "CUSTOMER"


class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


@dataclass(frozen=True)
class Turn:
    idx: int
    speaker: Speaker
    text: str


@dataclass(frozen=True)
class Event:
    name: str
    turn_idx: int
    speaker: Speaker
    evidence: str = ""


@dataclass(frozen=True)
class Call:
    call_id: str
    start_time: str
    customer_tz: str
    turns: tuple[Turn, ...]
    labels: tuple[tuple[str, Optional[int]], ...] = ()

    @staticmethod
    def from_dict(d: dict) -> "Call":
        turns = tuple(
            Turn(int(t["idx"]), Speaker(t["speaker"]), str(t["text"]))
            for t in d.get("turns", [])
        )
        labels = tuple(
            (v["rule"], v.get("turn"))
            for v in d.get("label", {}).get("violations", [])
        )
        return Call(d["call_id"], d["start_time"], d["customer_tz"], turns, labels)

    def to_dict(self) -> dict:
        return {
            "call_id": self.call_id,
            "start_time": self.start_time,
            "customer_tz": self.customer_tz,
            "turns": [
                {"idx": t.idx, "speaker": t.speaker.value, "text": t.text}
                for t in self.turns
            ],
            "label": {
                "violations": [{"rule": r, "turn": i} for r, i in self.labels]
            },
        }


@dataclass(frozen=True)
class Violation:
    rule_id: str
    severity: Severity
    turn_idx: Optional[int]
    evidence: str
    source: str                    # "rule" or "ml"
    score: Optional[float] = None  # calibrated probability, ML only


@dataclass(frozen=True)
class Verdict:
    call_id: str
    violations: tuple[Violation, ...] = ()

    @property
    def passed(self) -> bool:
        return len(self.violations) == 0