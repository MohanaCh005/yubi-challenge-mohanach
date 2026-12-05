from yubi_audit.generator import generate_call, generate_dataset, luhn_valid_card
import random


def luhn_ok(s: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(s)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def test_luhn_generator_is_valid():
    rng = random.Random(1)
    for _ in range(200):
        assert luhn_ok(luhn_valid_card(rng))


def test_deterministic():
    a = generate_dataset(50, seed=7)
    b = generate_dataset(50, seed=7)
    assert [c.to_dict() for c in a] == [c.to_dict() for c in b]


def test_labels_match_requested_violation():
    for v in ["H1", "H2", "H3", "H4", "H5", "H6"]:
        c = generate_call(3, 0, v)
        assert c.labels[0][0] == v


def test_clean_call_has_no_labels():
    assert generate_call(3, 0, None).labels == ()


def test_splits_use_different_wording():
    t = {x.text for c in generate_dataset(30, 1, split="train") for x in c.turns}
    h = {x.text for c in generate_dataset(30, 1, split="heldout") for x in c.turns}
    assert t.isdisjoint(h)