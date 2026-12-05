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

## Tier 1: Deterministic Hard Rules (H1–H6)
Some policies are absolute. The agent must verify identity before disclosing a balance (H1). It must disclose that the call is recorded within the first 3 turns (H2). It must never read a Luhn-valid credit card (H3).

How it works: We use a YAML-driven state machine. If a transcript says "Your balance is 500 rupees" at Turn 3, but "You are verified" at Turn 4, the engine catches the precedence failure and fails the call.

Why: Hard rules are 100% explainable and guarantee zero false negatives for critical safety breaches.

             