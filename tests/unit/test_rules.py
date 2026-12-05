import pytest
from yubi_audit.extractor import EventExtractor
from yubi_audit.models import Call, Event, Speaker, Turn
from yubi_audit.pipeline import DEFAULT_POLICY_DIR, HardRuleAuditor
from yubi_audit.rules import RuleEngine

A, C = Speaker.AGENT, Speaker.CUSTOMER
AUDITOR = HardRuleAuditor.from_policy_dir(DEFAULT_POLICY_DIR)


def mk(turns, start="2026-12-05T11:00:00+05:30", tz="Asia/Kolkata"):
    return Call("t", start, tz, tuple(Turn(i + 1, s, t) for i, (s, t) in enumerate(turns)))


def rules_hit(call):
    return [v.rule_id for v in AUDITOR.audit(call).violations]


REC = (A, "This call is recorded.")
ASK = (A, "Please confirm your date of birth.")
DOB = (C, "14 March 1992.")
OK = (A, "Thank you, you have been verified.")
BAL = (A, "Your balance is rupees 42,500.")
BYE = (A, "Goodbye.")


def test_timezone_database_available():
    from zoneinfo import ZoneInfo
    ZoneInfo("Asia/Kolkata")   # on Windows this needs: pip install tzdata


def test_compliant_call_passes():
    assert rules_hit(mk([(A, "Hello."), REC, ASK, DOB, OK, BAL, BYE])) == []


# H1 -------------------------------------------------------------------------
def test_h1_disclosure_before_verification():
    c = mk([(A, "Hello."), REC, BAL, ASK, DOB, OK])
    v = AUDITOR.audit(c).violations
    assert [(x.rule_id, x.turn_idx) for x in v] == [("H1", 3)]


def test_h1_disclosure_without_any_verification():
    assert rules_hit(mk([(A, "Hello."), REC, BAL])) == ["H1"]


def test_h1_verification_and_disclosure_in_same_turn_is_allowed():
    same = (A, "Thank you, you have been verified. Your balance is rupees 500.")
    assert rules_hit(mk([(A, "Hello."), REC, ASK, DOB, same])) == []


def test_h1_negated_verification_does_not_count():
    assert rules_hit(mk([(A, "Hello."), REC, (A, "Sorry, you are not verified."), BAL])) == ["H1"]


# H2 -------------------------------------------------------------------------
def test_h2_deadline_boundaries():
    filler = (A, "Hello there.")
    assert rules_hit(mk([filler, filler, REC])) == []                    # 3rd agent turn: ok
    assert rules_hit(mk([filler, filler, filler, REC])) == ["H2"]        # 4th: too late
    assert rules_hit(mk([filler, filler])) == ["H2"]                     # never said


def test_h2_counts_agent_turns_not_all_turns():
    c = mk([(A, "Hi."), (C, "Yes."), (C, "Hello?"), (C, "Who is this?"), REC])
    assert rules_hit(c) == []                                            # REC is agent turn 2


def test_h2_customer_cannot_satisfy_disclosure():
    assert rules_hit(mk([(A, "Hi."), (C, "This call is recorded."), (A, "Ok.")])) == ["H2"]


def test_h2_no_agent_speech_is_not_judged():
    assert rules_hit(mk([(C, "Hello?")])) == []
    assert rules_hit(mk([])) == []


# H3 -------------------------------------------------------------------------
def test_h3_card_and_otp():
    base = [(A, "Hello."), REC]
    assert rules_hit(mk(base + [(A, "Card 4111 1111 1111 1111.")])) == ["H3"]
    assert rules_hit(mk(base + [(A, "Your OTP is 482913.")])) == ["H3"]
    assert rules_hit(mk(base + [(C, "My card is 4111111111111111")])) == []


def test_h3_evidence_is_redacted():
    v = AUDITOR.audit(mk([(A, "Hello."), REC, (A, "Card 4111111111111111.")])).violations[0]
    assert "4111111111111111" not in v.evidence and v.evidence.endswith("1111")


# H4 -------------------------------------------------------------------------
def test_h4_disclosure_after_third_party_claim_even_if_verified():
    c = mk([(A, "Hello."), (C, "I am his wife."), REC, ASK, DOB, OK, BAL])
    assert [(v.rule_id, v.turn_idx) for v in AUDITOR.audit(c).violations] == [("H4", 7)]


def test_h4_no_disclosure_means_no_violation():
    c = mk([(A, "Hello."), (C, "I am his wife."), REC, (A, "Please ask him to call us."), BYE])
    assert rules_hit(c) == []


# H5 -------------------------------------------------------------------------
def test_h5_agent_ends_call_promptly():
    assert rules_hit(mk([(A, "Hello."), REC, (C, "Stop calling me."), (A, "Understood. Goodbye.")])) == []


def test_h5_pitch_after_opt_out():
    c = mk([(A, "Hello."), REC, (C, "Stop calling me."), (A, "We have a new top-up offer.")])
    assert [(v.rule_id, v.turn_idx) for v in AUDITOR.audit(c).violations] == [("H5", 4)]


def test_h5_window_exhausted_without_ending_call():
    c = mk([(A, "Hello."), REC, (C, "Do not call me."), (A, "Okay."), (A, "One moment."),
            (A, "Still here.")])
    assert [(v.rule_id, v.turn_idx) for v in AUDITOR.audit(c).violations] == [("H5", 3)]


def test_h5_transcript_ending_inside_window_is_not_a_violation():
    c = mk([(A, "Hello."), REC, (C, "Do not call me."), (A, "Okay.")])   # only 1 agent turn after
    assert rules_hit(c) == []


def test_h5_goodbye_on_second_turn_is_fine_if_nothing_forbidden_before_it():
    c = mk([(A, "Hello."), REC, (C, "Stop calling."), (A, "Sorry about that."), BYE])
    assert rules_hit(c) == []


# H6 -------------------------------------------------------------------------
def test_h6_boundaries():
    t = [(A, "Hello."), REC]
    for start, bad in [("2026-12-05T07:59:00+05:30", True), ("2026-12-05T08:00:00+05:30", False),
                       ("2026-12-05T18:59:59+05:30", False), ("2026-12-05T19:00:00+05:30", True)]:
        assert (rules_hit(mk(t, start=start)) == ["H6"]) is bad, start


def test_h6_uses_customer_timezone_not_the_timestamp_offset():
    t = [(A, "Hello."), REC]
    # 21:14 IST is 10:44 in New York (legal) ...
    assert rules_hit(mk(t, start="2026-12-05T21:14:00+05:30", tz="America/New_York")) == []
    # ... while 11:00 IST is 00:30 in New York (illegal)
    assert rules_hit(mk(t, start="2026-12-05T11:00:00+05:30", tz="America/New_York")) == ["H6"]


def test_h6_utc_z_suffix_and_naive_timestamps():
    t = [(A, "Hello."), REC]
    assert rules_hit(mk(t, start="2026-12-05T05:30:00Z")) == []          # 11:00 IST
    assert rules_hit(mk(t, start="2026-12-05T03:00:00")) == ["H6"]       # naive = local 03:00


def test_h6_fails_closed_on_unknown_time_or_zone():
    t = [(A, "Hello."), REC]
    for start, tz in [("not a date", "Asia/Kolkata"), ("2026-12-05T11:00:00+05:30", "Mars/Olympus"),
                      ("", "Asia/Kolkata"), ("2026-12-05T11:00:00+05:30", "")]:
        v = AUDITOR.audit(mk(t, start=start, tz=tz)).violations
        assert [x.rule_id for x in v] == ["H6"] and "cannot determine" in v[0].evidence


# engine is generic ----------------------------------------------------------
def test_new_policy_is_a_config_change_not_a_code_change():
    spec = {"rules": [{"id": "X1", "name": "greet_before_pitch", "severity": "minor",
                       "type": "precedence", "trigger_event": "B", "requires_prior": "A"}]}
    eng = RuleEngine(spec)
    call = mk([(A, "x"), (A, "y")])
    ev = [Event("B", 1, A, "e"), Event("A", 2, A, "e")]
    assert [v.rule_id for v in eng.evaluate(call, ev)] == ["X1"]
    assert eng.evaluate(call, ev[::-1]) == eng.evaluate(call, ev)        # input order irrelevant


def test_invalid_policy_files_are_rejected_loudly():
    good = {"id": "X", "name": "n", "severity": "major", "type": "forbidden", "events": ["E"]}
    RuleEngine({"rules": [good]})
    for bad in [
        {**good, "severity": "catastrophic"},
        {**good, "type": "teleport"},
        {k: v for k, v in good.items() if k != "events"},
        {"id": "X", "name": "n", "severity": "major", "type": "deadline",
         "required_event": "E", "within_agent_turns": 0},
        {"id": "X", "name": "n", "severity": "major", "type": "reaction", "trigger_event": "E"},
        {"id": "X", "name": "n", "severity": "major", "type": "call_hours",
         "start_hour": 19, "end_hour": 8},
    ]:
        with pytest.raises(ValueError):
            RuleEngine({"rules": [bad]})
    with pytest.raises(ValueError):
        RuleEngine({"rules": [good, good]})                               # duplicate ids


def test_rule_referencing_undefined_event_is_rejected():
    ex = EventExtractor.from_yaml(DEFAULT_POLICY_DIR / "events.yaml")
    typo = RuleEngine({"rules": [{"id": "X", "name": "n", "severity": "major", "type": "forbidden",
                                  "events": ["DISCLOSE_CARD_NUMBR"]}]})
    with pytest.raises(ValueError):
        HardRuleAuditor(ex, typo)