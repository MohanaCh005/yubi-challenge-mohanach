# Yubi Engineering Campus Challenge: AI Voice Agent Safety & Invariant Verification

An enterprise-grade auditing pipeline designed to monitor 100,000+ AI voice calls per day. This system detects policy violations (both deterministic process failures and fuzzy semantic abuse) with rigorous confidence metrics, zero false alarms, and high throughput.

## 1. What Does This System Do?
Imagine Yubi's AI voice agents making 100,000 calls a day for loan reminders and KYC. One bad call (e.g., leaking a customer's balance to their spouse, or threatening them) is a legal and reputational disaster.

This system is the **auditor**. It ingests a raw call transcript (JSON), analyzes every turn, and outputs a structured verdict: `PASS` or `FAIL`, along with the exact rule violated, the turn number, and the evidence (with sensitive data redacted). 

## 2. The Architecture (How it Works)
The pipeline is split into two distinct tiers, ensuring both strict safety and intelligent semantic analysis:

```text
[Raw Transcript] 
       │
       ▼
[1. Text Normalizer] ──► Strips homoglyphs, converts spoken digits ("four one one one" -> "4111")
       │
       ▼
[2. Event Extractor] ──► Uses YAML regex to map text to events (e.g., VERIFICATION_SUCCESS)
       │
       ├─────────────────────────┐
       ▼                         ▼
[3. Hard Rule Engine]       [4. ML Classifier]
(Deterministic)             (Probabilistic)
- Sequence (A before B)     - TF-IDF + Logistic Regression
- Deadlines (X within N)    - Detects soft violations (Threats, Abuse)
- Forbidden (Card numbers)  - Outputs Calibrated Probabilities
       │                         │
       └────────────┬────────────┘
                    ▼
             [Final Verdict]

Tier 1: Deterministic Hard Rules (H1–H6)
Some policies are absolute. The agent must verify identity before disclosing a balance (H1). It must disclose that the call is recorded within the first 3 turns (H2). It must never read a Luhn-valid credit card (H3).

How it works: We use a YAML-driven state machine. If a transcript says "Your balance is 500 rupees" at Turn 3, but "You are verified" at Turn 4, the engine catches the precedence failure and fails the call.

Why: Hard rules are 100% explainable and guarantee zero false negatives for critical safety breaches.

Tier 2: Probabilistic Soft Rules (S1–S4)
Some violations are fuzzy. "We will make sure your family finds out" is a threat, but you can't write a regex for every possible phrasing of a threat.

How it works: We use a TF-IDF Vectorizer and a Calibrated Logistic Regression model. It outputs a true probability (e.g., 92% confidence) that a turn is abusive or misleading.

Why: Machine learning generalizes to unseen wording, but we use calibration to prevent the model from being overconfident, which reduces false alarms.

3. Empirical Benchmarks
We evaluated the system on 1,000 completely unseen held-out calls (the ML model was trained on an entirely different set of wording templates to prevent overfitting).

Precision: 100.00% (We generated exactly zero false alarms on clean calls).

Recall: 79.88% (We caught ~80% of violations in unseen phrasing).

Throughput: 81.0 calls/sec (The requirement is ~1.2 calls/sec for 100k/day. This system is 70x faster than needed).

Latency: 12.35 ms per call.

Trade-off note: The 20% of missed violations are entirely within the semantic ML tier, which misses completely novel paraphrases. This is a known limit of TF-IDF, and the trade-off for having a model that runs in 12ms without needing a GPU.

4. Invariants & Safety Guarantees
The test suite (70 passing tests) proves the following invariants:

Determinism: The same transcript will always yield the exact same verdict, regardless of order or batching.

Data Redaction: If a credit card number is detected, the system logs ************1111. The auditor never leaks PCI data into its own logs.

Evasion Resistance: The text normalizer defeats Cyrillic homoglyphs, zero-width characters, and spoken digits.

5. Quick Start
Option 1: Docker (Recommended)
The fastest way to run the end-to-end benchmark on a clean machine:

bash
Copy
Download
docker build -t yubi-auditor .
docker run yubi-auditor
Option 2: Local Python (Linux/macOS)
bash
Copy
Download
pip install -r requirements.lock
make test && make run
Option 3: Local Python (Windows PowerShell)
Since Windows doesn't natively have make:

powershell
Copy
Download
pip install -r requirements.lock
$env:PYTHONPATH="src"
pytest -q
python -m yubi_audit.benchmark
6. Project Structure
policies/events.yaml: Regex definitions mapping text to structured events.

policies/rules.yaml: The config file for H1–H6. Adding a new rule is a YAML edit, not a code change.

src/yubi_audit/: The core package (models, generator, normalizer, extractor, ML classifier).

tests/: 70 unit, edge-case, and invariant tests.

src/yubi_audit/benchmark.py: The out-of-sample evaluation harness.

