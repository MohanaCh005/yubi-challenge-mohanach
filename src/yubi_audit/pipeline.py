"""Hard-rule auditing pipeline: transcript -> events -> rules -> verdict."""
from __future__ import annotations

from pathlib import Path

from .extractor import EventExtractor
from .models import Call, Verdict
from .rules import RuleEngine
from .ml_classifier import SoftClassifier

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
    from .ml_classifier import SoftClassifier

class FullAuditor:
    """Combines deterministic hard rules (H1-H6) and ML soft rules (S1-S4)."""
    def __init__(self, hard_auditor: HardRuleAuditor, soft_classifier: SoftClassifier):
        self.hard = hard_auditor
        self.soft = soft_classifier

    @classmethod
    def from_policy_dir(cls, policy_dir: str | Path = DEFAULT_POLICY_DIR) -> "FullAuditor":
        hard = HardRuleAuditor.from_policy_dir(policy_dir)
        soft = SoftClassifier()
        soft.train()  # Trains the TF-IDF + Logistic Regression model
        return cls(hard, soft)

    def audit(self, call: Call) -> Verdict:
        hard_verdict = self.hard.audit(call)
        soft_violations = self.soft.predict(call)
        
        # Merge and return
        return Verdict(
            call_id=call.call_id,
            violations=hard_verdict.violations + tuple(soft_violations)
        )