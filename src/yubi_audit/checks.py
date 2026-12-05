"""Small, pure validation helpers."""
from __future__ import annotations


def luhn_valid(number: str) -> bool:
    """Standard Luhn checksum. Only ASCII digit strings can be valid."""
    if not number or not (number.isascii() and number.isdigit()):
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:          # double every second digit from the right
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0