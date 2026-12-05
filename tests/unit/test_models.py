from yubi_audit.models import Call, Verdict


def test_call_roundtrip():
    d = {
        "call_id": "c1",
        "start_time": "2026-12-05T10:00:00+05:30",
        "customer_tz": "Asia/Kolkata",
        "turns": [{"idx": 1, "speaker": "AGENT", "text": "Hello"}],
        "label": {"violations": [{"rule": "H2", "turn": None}]},
    }
    assert Call.from_dict(d).to_dict() == d


def test_empty_verdict_passes():
    assert Verdict("c1").passed