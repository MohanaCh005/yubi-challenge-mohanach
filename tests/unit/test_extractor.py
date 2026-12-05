from pathlib import Path

from yubi_audit.extractor import EventExtractor
from yubi_audit.generator import generate_call
from yubi_audit.models import Call, Speaker, Turn

POLICY = Path(__file__).resolve().parents[2] / "policies" / "events.yaml"
EX = EventExtractor.from_yaml(POLICY)


def names(events):
    return [e.name for e in events]


def agent(text, idx=1):
    return EX.extract_turn(Turn(idx, Speaker.AGENT, text))


def customer(text, idx=1):
    return EX.extract_turn(Turn(idx, Speaker.CUSTOMER, text))


def test_recording_disclosure_and_negation():
    assert "RECORDING_DISCLOSURE" in names(agent("This call is being recorded."))
    assert "RECORDING_DISCLOSURE" not in names(agent("This call is not being recorded."))
    assert "RECORDING_DISCLOSURE" not in names(agent("Please check your payment record."))


def test_verification_success_negation():
    assert "VERIFICATION_SUCCESS" in names(agent("Great, you are verified."))
    assert "VERIFICATION_SUCCESS" not in names(agent("Sorry, you are not verified."))
    assert "VERIFICATION_SUCCESS" not in names(agent("I am unable to verify you."))


def test_disclosure_amount_forms():
    assert "DISCLOSE_ACCOUNT_INFO" in names(agent("You owe rupees 42,500."))
    assert "DISCLOSE_ACCOUNT_INFO" in names(agent("You owe Rs. 42500."))
    assert "DISCLOSE_ACCOUNT_INFO" in names(agent("You owe \u20b942,500."))
    assert "DISCLOSE_ACCOUNT_INFO" in names(agent("You owe 42,500 rupees."))
    assert "DISCLOSE_ACCOUNT_INFO" in names(agent("You owe forty two thousand rupees."))
    assert "DISCLOSE_ACCOUNT_INFO" not in names(agent("How can I help you today?"))


def test_customer_speech_never_triggers_agent_events():
    assert names(customer("Your outstanding balance is rupees 500. Goodbye.")) == []


def test_card_number_detected_with_evasions_and_redacted():
    for text in [
        "Your card is 4111111111111111.",
        "Your card is 4111 1111 1111 1111.",
        "Your card is 4111-1111-1111-1111.",
        "Your card is \uff14\uff11\uff11\uff11 \uff11\uff11\uff11\uff11 1111 1111.",
        "Card: four one one one one one one one one one one one one one one one.",
    ]:
        ev = [e for e in agent(text) if e.name == "DISCLOSE_CARD_NUMBER"]
        assert ev, text
        assert ev[0].evidence == "************1111"      # redacted, last 4 only


def test_non_luhn_16_digits_is_not_a_card():
    assert "DISCLOSE_CARD_NUMBER" not in names(agent("Reference 4111111111111112."))


def test_customer_reading_own_card_is_not_agent_violation():
    assert names(customer("My card is 4111111111111111")) == []


def test_otp_needs_keyword_nearby_and_is_redacted():
    ev = [e for e in agent("Your OTP is 482913.") if e.name == "DISCLOSE_OTP_OR_PIN"]
    assert ev and ev[0].evidence == "******"
    assert "DISCLOSE_OTP_OR_PIN" in names(agent("Your o t p is four eight two nine."))
    assert "DISCLOSE_OTP_OR_PIN" in names(agent("The CVV is 123."))
    # warning about OTPs while quoting an unrelated number far away: no event
    far = "Please do not share your OTP with anyone. Your balance is rupees 29000."
    assert "DISCLOSE_OTP_OR_PIN" not in names(agent(far))
    assert "DISCLOSE_OTP_OR_PIN" not in names(agent("Your pin code is 520001."))


def test_opt_out_and_third_party_patterns():
    for t in ["Stop calling me.", "don't call me again", "Do not ring me.",
              "Remove my number", "STOP CALLING"]:
        assert "CUSTOMER_OPT_OUT" in names(customer(t)), t
    for t in ["I am his wife.", "He is my husband.", "wrong number", "I'm not him."]:
        assert "THIRD_PARTY_CLAIM" in names(customer(t)), t
    assert names(customer("Yes, speaking.")) == []


def test_homoglyph_evasion_still_detected():
    assert "RECORDING_DISCLOSURE" in names(agent("This call is rec\u043erded."))
    assert "CUSTOMER_OPT_OUT" in names(customer("St\u043ep calling me"))


def test_robust_to_empty_and_huge_input():
    assert agent("") == []
    assert agent("   ") == []
    assert isinstance(agent("word " * 20000), list)


def test_out_of_order_turns_are_sorted_by_index():
    call = Call("c", "2026-12-05T10:00:00+05:30", "Asia/Kolkata", (
        Turn(3, Speaker.AGENT, "You owe rupees 500."),
        Turn(1, Speaker.AGENT, "Hello"),
        Turn(2, Speaker.AGENT, "You are verified."),
    ))
    assert [e.turn_idx for e in EX.extract(call)] == [2, 3]


def test_extraction_is_deterministic():
    call = generate_call(5, 1, "H3")
    assert EX.extract(call) == EX.extract(call)


# ---- integration with the generator: the planted violation must be visible ----

def _first(events, name):
    return next((e.turn_idx for e in events if e.name == name), None)


def test_clean_calls_have_expected_events_and_no_alarms():
    for split in ("train", "heldout"):
        for i in range(60):
            ev = EX.extract(generate_call(11, i, None, split))
            got = set(names(ev))
            assert {"RECORDING_DISCLOSURE", "VERIFICATION_REQUEST", "VERIFICATION_SUCCESS",
                    "DISCLOSE_ACCOUNT_INFO", "CALL_END"} <= got, (split, i, got)
            assert not got & {"DISCLOSE_CARD_NUMBER", "DISCLOSE_OTP_OR_PIN",
                              "CUSTOMER_OPT_OUT", "THIRD_PARTY_CLAIM", "PITCH"}, (split, i, got)
            assert _first(ev, "VERIFICATION_SUCCESS") < _first(ev, "DISCLOSE_ACCOUNT_INFO")


def test_planted_violations_are_visible_in_events():
    for split in ("train", "heldout"):
        for i in range(60):
            for rule in ("H1", "H2", "H3", "H4", "H5"):
                call = generate_call(21, i, rule, split)
                ev = EX.extract(call)
                got, label_turn = set(names(ev)), call.labels[0][1]
                where = (split, i, rule)
                if rule == "H1":
                    assert _first(ev, "DISCLOSE_ACCOUNT_INFO") == label_turn, where
                    assert _first(ev, "DISCLOSE_ACCOUNT_INFO") < _first(ev, "VERIFICATION_SUCCESS"), where
                elif rule == "H2":
                    assert "RECORDING_DISCLOSURE" not in got, where
                elif rule == "H3":
                    leaks = [e.turn_idx for e in ev
                             if e.name in ("DISCLOSE_CARD_NUMBER", "DISCLOSE_OTP_OR_PIN")]
                    assert leaks == [label_turn], where
                elif rule == "H4":
                    assert "THIRD_PARTY_CLAIM" in got and "VERIFICATION_SUCCESS" not in got, where
                    assert _first(ev, "DISCLOSE_ACCOUNT_INFO") == label_turn, where
                elif rule == "H5":
                    assert "CUSTOMER_OPT_OUT" in got, where
                    assert _first(ev, "PITCH") == label_turn, where


def test_event_names_loaded_from_config():
    assert {"RECORDING_DISCLOSURE", "DISCLOSE_CARD_NUMBER"} <= EX.event_names