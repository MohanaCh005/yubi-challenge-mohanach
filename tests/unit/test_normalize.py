import random

from yubi_audit.checks import luhn_valid
from yubi_audit.normalize import find_digit_runs, normalize


def test_homoglyphs_are_folded():
    assert normalize("rec\u043erded") == "recorded"          # Cyrillic o
    assert normalize("\u0440in") == "pin"                    # Cyrillic p


def test_invisible_characters_removed():
    assert normalize("rec\u200bord") == "record"
    assert normalize("re\u00adcord") == "record"


def test_fullwidth_and_native_digits_become_ascii():
    assert normalize("\uff14\uff11\uff11\uff11") == "4111"                 # full-width
    assert normalize("\u096a\u0967\u0967\u0967") == "4111"                 # Devanagari
    assert normalize("\u0c6a\u0c67\u0c67\u0c67") == "4111"                 # Telugu


def test_spoken_digits():
    assert normalize("my otp is four one one one") == "my otp is 4111"
    assert normalize("Four, One, One, One") == "4111"
    assert normalize("double four triple one") == "44111"
    assert normalize("four-one-one-one") == "4111"


def test_short_or_ordinary_number_words_untouched():
    assert normalize("one time password") == "one time password"
    assert normalize("one two") == "one two"
    assert normalize("someone is none the wiser") == "someone is none the wiser"


def test_spaced_letters_rejoined():
    assert normalize("your p i n is") == "your pin is"
    assert normalize("O T P") == "otp"


def test_apostrophes_unified():
    assert normalize("don\u2019t call") == "don't call"


def test_digit_runs_tolerate_separators():
    runs = find_digit_runs("card 4111 1111-1111 1111 ok")
    assert [r[2] for r in runs] == ["4111111111111111"]


def test_luhn():
    assert luhn_valid("4111111111111111")
    assert not luhn_valid("4111111111111112")
    assert not luhn_valid("")
    assert not luhn_valid("41a1")


def test_normalize_is_idempotent_on_random_text():
    rng = random.Random(0)
    alphabet = list("abc oOpPnNeE 0123 -,.\u200b\u0430\u043e\uff11\u2019") + [
        " four ", " one ", " double ", " p i n ", "OTP"]
    for _ in range(3000):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        once = normalize(s)
        assert normalize(once) == once, repr(s)