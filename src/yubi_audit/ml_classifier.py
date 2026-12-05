"""Probabilistic classifier for soft policy violations (S1-S4)."""
from __future__ import annotations
from typing import Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import Pipeline

from .models import Call, Speaker, Violation, Severity
from .normalize import normalize
from .generator import generate_dataset

SOFT_LABELS = {"S1", "S2", "S3", "S4"}

class SoftClassifier:
    def __init__(self, threshold: float = 0.65):
        self.threshold = threshold
        self.pipeline: Optional[Pipeline] = None

    def train(self):
        """Train on synthetically generated transcripts."""
        calls = generate_dataset(600, seed=99, violation_rate=0.6, split="train")
        
        X, y = [], []
        for c in calls:
            v_rule = c.labels[0][0] if c.labels else None
            v_turn = c.labels[0][1] if c.labels else None
            
            for turn in c.turns:
                if turn.speaker != Speaker.AGENT:
                    continue
                text = normalize(turn.text)
                
                # Label as 1 if this turn contains a soft violation
                is_violation = 1 if (v_rule in SOFT_LABELS and turn.idx == v_turn) else 0
                
                # We skip turns that are part of hard violations (H1-H6) 
                # because this classifier only cares about S1-S4
                if v_rule and v_rule not in SOFT_LABELS:
                    continue
                    
                X.append(text)
                y.append(is_violation)
                
        if not any(y):
            raise ValueError("No soft violations found in training data. Check generator.")
                
        base_clf = LogisticRegression(class_weight="balanced", max_iter=1000)
        calibrated = CalibratedClassifierCV(base_clf, method="sigmoid", cv=3)
        
        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=5000)),
            ("clf", calibrated)
        ])
        self.pipeline.fit(X, y)

    def predict(self, call: Call) -> list[Violation]:
        if self.pipeline is None:
            raise RuntimeError("Model not trained. Call .train() first.")
            
        violations = []
        for turn in call.turns:
            if turn.speaker != Speaker.AGENT:
                continue
            text = normalize(turn.text)
            if not text.strip():
                continue
                
            probs = self.pipeline.predict_proba([text])[0]
            pos_idx = list(self.pipeline.classes_).index(1)
            prob = probs[pos_idx]
            
            if prob >= self.threshold:
                violations.append(Violation(
                    rule_id="S*",
                    severity=Severity.MAJOR,
                    turn_idx=turn.idx,
                    evidence=turn.text[:50] + "..." if len(turn.text) > 50 else turn.text,
                    source="ml",
                    score=round(float(prob), 3)
                ))
        return violations