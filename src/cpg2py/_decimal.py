"""Decimal integer parsing and message formatting.

Decimal text of any length converts to int. A placeholder stands for a
value whose decimal text Python refuses to write.
"""

from __future__ import annotations

from typing import Any

# Digits converted per step: below the lowest limit that
# sys.set_int_max_str_digits accepts, which is 640.
_STEP = 600


def is_ascii_decimal(text: str) -> bool:
    """Return whether text consists of one or more ASCII digits."""
    return text.isascii() and text.isdecimal()


def file_int(value: int | float | str) -> int:
    """Read an integer field that permits signed decimal text."""
    if isinstance(value, str):
        # Check the digits only. int checks the placement of the sign
        # and separators in the original text.
        digits = value.strip().lstrip("+-").replace("_", "")
        if not is_ascii_decimal(digits):
            raise ValueError(f"invalid literal for int() with base 10: {value!r}")
    return int(value)


def decimal_int(text: str) -> int:
    """Return the int of text, one or more ASCII decimal digits.

    Python refuses int(text) for a text of more digits than
    sys.get_int_max_str_digits; such a text is converted in steps of
    fewer digits, in time quadratic in its length.

    Raises:
        ValueError: If text is empty or contains a character outside
            the ASCII digits 0-9.
    """
    if not is_ascii_decimal(text):
        raise ValueError(f"not decimal digits: {text[:40]!r}")
    try:
        return int(text)
    except ValueError:
        value = 0
        for at in range(0, len(text), _STEP):
            part = text[at : at + _STEP]
            value = value * 10 ** len(part) + int(part)
        return value


def shown(value: Any) -> str:
    """Return the text of value for a message.

    Python refuses the decimal text of an int with more digits than
    sys.get_int_max_str_digits allows, alone or inside a list. Name such
    a value by its type between angle brackets, as in <int too long to
    write>. A tuple such as an edge identifier with such an edge key
    keeps its other items.
    """
    try:
        return repr(value)
    except ValueError:
        if isinstance(value, tuple):
            return f"({', '.join(shown(part) for part in value)})"
        return f"<{type(value).__name__} too long to write>"
