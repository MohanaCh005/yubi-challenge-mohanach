# Problem 4 — AI Voice Agent Safety & Invariant Verification

**Candidate Name:** [Mohana Keerthana Chaluvadi]
**Institution & Roll Identifier:** [Vellore Institute of Technology, Amaravati | 23BCE8332]
**GitHub Repository Link:** https://github.com/MohanaCh005/yubi-challenge-mohanach.git
**Target Commit Hash:** aee1258

## 1. Problem Definition
We must audit AI voice agents at scale (100k calls/day) to detect policy violations and safety breaches. The system must distinguish between deterministic process failures (e.g., verifying identity before disclosing balance) and probabilistic semantic failures (e.g., threatening tone), while providing rigorous confidence metrics for the latter.

## 2. Solution Approach with usecase
- **Ingestion:** Reads JSON transcripts.
- **Event Extraction:** Text is normalized (stripping homoglyphs, converting spoken digits) and mapped to events via YAML regex.
- **Hard Rule Engine:** Validates precedence (H1), deadlines (H2, H5), and forbidden data (H3). Runs as a state machine over agent turns.
- **ML Classifier:** TF-IDF + Logistic Regression detects soft violations (S1-S4), outputting a calibrated probability.
- **Decision:** Merges both tiers into a final Verdict with redacted evidence.

## 3. User Interface Design
A CLI-based benchmark harness. Evaluators can run `make run` to see a live metrics dashboard, latency percentiles, and precision/recall on unseen data.

## 4. System Architecture & Technical Approach
- **Regex + State Machine:** Deterministic, interpretable rules in YAML.
- **ML:** `TfidfVectorizer` and `CalibratedClassifierCV` (sigmoid) to output true probabilities, preventing overconfident false positives.
- **Normalization:** Unicode NFKC, homoglyph folding, and spoken digit extraction ensure adversarial evasion (e.g., "four one one one") is caught.

## 5. Invariants, Concurrency & Edge Conditions
- **Invariant 1:** No account details disclosed without prior verification. Enforced via state-tracker. Tested with `test_hard_rule_invariants.py`.
- **Invariant 2:** Auditing is deterministic. Same transcript yields the same verdict (tested via Hypothesis).
- **Edge Cases:** Empty transcripts, out-of-order turns, split card numbers, and Cyrillic homoglyphs are explicitly tested.

## 6. Empirical Benchmarks & Performance Metrics
*(Fill in the exact numbers from your benchmark run)*
- **Throughput:** [X] calls/second (well above the 1.2 calls/sec requirement).
- **Latency:** [Y] ms per call.
- **Out-of-Sample Precision:** [Z]% (on 1,000 unseen calls).
- **Out-of-Sample Recall:** [W]%.
- **Environment:** Windows 11, Python 3.15, 8GB RAM.

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-off:** Regex (Rule Engine) is fast and 100% explainable but brittle to unseen paraphrasing. ML (Classifier) generalizes but is a black box. We merged both: rules guarantee critical safety, ML catches fuzzy abuse.
- **Scalability Limit at 10x:** At 1.2M calls/day (~14 calls/sec), the single-threaded ML inference becomes the bottleneck. Remediation: Move to asynchronous processing via Celery/Redis, batch the TF-IDF transforms, and use ONNX runtime for the classifier.

## 8. AI Assistance Audit Log
- **Tools used:** Claude for architecture design and code generation.
- **Bug 1 (Lockfile):** AI suggested `pip freeze > requirements.lock` in PowerShell, which outputs UTF-16. This breaks Docker. Fixed by using `Set-Content -Encoding ascii`.
- **Bug 2 (Generator):** AI placed `raise ValueError` above the new S1-S4 soft violation block in the generator, making the ML training crash with "No soft violations found". Fixed by moving the raise to the bottom.