"""Hard-rule auditing pipeline: transcript -> events -> rules -> verdict."""
from __future__ import annotations

from pathlib import Path

from .extractor import EventExtractor
from .models import Call, Verdict
from .rules import RuleEngine

DEFAULT_POLICY_DIR = Path(__file__).resolve().parents[2] / "policies"


class HardRuleAuditor:
    def __init__(self, extractor: EventExtractor, engine: RuleEngine):
        # A typo in a policy file must be a loud error, never a rule that
        # silently never fires.
        unknown = engine.referenced_events - extractor.event_names
        if unknown:
            raise ValueError(f"rules reference undefined events: {sorted(unknown)}")
        self.extractor, self.engine = extractor, engine

    @classmethod
    def from_policy_dir(cls, policy_dir: str | Path = DEFAULT_POLICY_DIR) -> "HardRuleAuditor":
        d = Path(policy_dir)
        return cls(EventExtractor.from_yaml(d / "events.yaml"),
                   RuleEngine.from_yaml(d / "rules.yaml"))

    def audit(self, call: Call) -> Verdict:
        events = self.extractor.extract(call)
        return Verdict(call.call_id, tuple(self.engine.evaluate(call, events)))