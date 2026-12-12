"""Conversion of decimal text of any length to int."""

from __future__ import annotations

# Digits converted per step: below the lowest limit that
# sys.set_int_max_str_digits accepts, which is 640.
_STEP = 600


def decimal_int(text: str) -> int:
    """Return the int of text, which str.isdecimal accepts.

    Python refuses int(text) for a text of more digits than
    sys.get_int_max_str_digits; such a text is converted in steps of
    fewer digits, in time quadratic in its length.
    """
    try:
        return int(text)
    except ValueError:
        value = 0
        for at in range(0, len(text), _STEP):
            part = text[at : at + _STEP]
            value = value * 10 ** len(part) + int(part)
        return value
