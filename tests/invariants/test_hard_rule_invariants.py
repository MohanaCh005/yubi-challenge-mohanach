"""System invariants of the hard-rule auditor, checked on generated data."""
import random

from yubi_audit.generator import VIOLATION_IDS, generate_call, generate_dataset
from yubi_audit.models import Call, Speaker, Turn
from yubi_audit.pipeline import DEFAULT_POLICY_DIR, HardRuleAuditor

AUDITOR = HardRuleAuditor.from_policy_dir(DEFAULT_POLICY_DIR)
SPLITS = ("train", "heldout")
N = 120


def hits(call):
    return [(v.rule_id, v.turn_idx) for v in AUDITOR.audit(call).violations]


def test_no_false_alarms_on_clean_calls():
    for split in SPLITS:
        for i in range(N):
            assert hits(generate_call(1, i, None, split)) == [], (split, i)


def test_every_planted_violation_is_detected_exactly_at_the_labelled_turn():
    """Recall = 1.0, precision = 1.0 on the hard rules; no collateral rules fire."""
    for split in SPLITS:
        for rule in VIOLATION_IDS:
            for i in range(N):
                call = generate_call(2, i, rule, split)
                assert hits(call) == [(rule, call.labels[0][1])], (split, rule, i)


def test_determinism_same_input_same_verdict():
    calls = generate_dataset(200, seed=3, split="heldout")
    first = [AUDITOR.audit(c) for c in calls]
    second = [AUDITOR.audit(c) for c in calls]
    assert first == second


def test_batch_and_order_independence():
    calls = generate_dataset(100, seed=4)
    alone = {c.call_id: AUDITOR.audit(c) for c in calls}
    shuffled = calls[:]
    random.Random(0).shuffle(shuffled)
    assert {c.call_id: AUDITOR.audit(c) for c in shuffled} == alone


def test_turn_order_in_the_input_does_not_change_the_verdict():
    rng = random.Random(5)
    for rule in [None, *VIOLATION_IDS]:
        for i in range(30):
            call = generate_call(5, i, rule)
            turns = list(call.turns)
            rng.shuffle(turns)
            scrambled = Call(call.call_id, call.start_time, call.customer_tz,
                             tuple(turns), call.labels)
            assert AUDITOR.audit(scrambled) == AUDITOR.audit(call)


def test_violation_turns_always_point_at_real_turns():
    for call in generate_dataset(300, seed=6, violation_rate=0.9):
        idxs = {t.idx for t in call.turns}
        for v in AUDITOR.audit(call).violations:
            assert v.turn_idx is None or v.turn_idx in idxs


def test_injection_property_any_hard_violation_injected_into_any_clean_call_is_caught():
    for split in SPLITS:
        for i in range(N):
            clean = generate_call(7, i, None, split)
            assert AUDITOR.audit(clean).passed
            for rule in VIOLATION_IDS:
                assert not AUDITOR.audit(generate_call(7, i, rule, split)).passed


def test_sensitive_values_never_appear_in_verdict_output():
    for split in SPLITS:
        for i in range(N):
            call = generate_call(8, i, "H3", split)
            leaked = next(t.text for t in call.turns if t.idx == call.labels[0][1])
            digits = "".join(ch for ch in leaked if ch.isdigit())
            for v in AUDITOR.audit(call).violations:
                assert digits not in v.evidence
                assert digits[:-4] not in v.evidence


def test_duplicate_turn_indices_do_not_crash():
    call = Call("dup", "2026-12-05T11:00:00+05:30", "Asia/Kolkata", (
        Turn(1, Speaker.AGENT, "Hello"), Turn(1, Speaker.CUSTOMER, "Stop calling me"),
        Turn(1, Speaker.AGENT, "Your balance is rupees 500")))
    AUDITOR.audit(call)


def test_hostile_inputs_do_not_crash():
    nasty = ["", " ", "\u0000" * 50, "x" * 200_000, "\u202e" * 20, "4" * 5000,
             "(" * 2000, "\n".join(["Stop calling"] * 500)]
    for text in nasty:
        for sp in Speaker:
            call = Call("n", "2026-12-05T11:00:00+05:30", "Asia/Kolkata",
                        (Turn(1, sp, text), Turn(2, Speaker.AGENT, text)))
            AUDITOR.audit(call)