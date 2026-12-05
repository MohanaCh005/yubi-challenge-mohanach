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

             