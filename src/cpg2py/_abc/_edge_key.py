"""The edge key check."""

from __future__ import annotations

from operator import index
from typing import Any

from .._decimal import decimal_int


def _refused(what: str) -> ValueError:
    return ValueError(f"an edge key is a non-negative integer, not {what}")


def _converted(value: Any) -> int:
    """Return the integer a value that is not an int stands for."""
    if isinstance(value, str):
        if not value.isdecimal():
            raise _refused(f"the text {value[:40]!r}")
        return decimal_int(value)
    if isinstance(value, float):
        if not value.is_integer():  # a fraction, an infinity or a NaN
            raise _refused(repr(value))
        return int(value)
    try:
        return index(value)
    except TypeError:
        raise _refused(f"a value of type {type(value).__name__}") from None


def edge_key(value: Any) -> int:
    """Return the edge key a value states.

    An int, a float whose value is an integer, a text of decimal
    digits of any length and an object with __index__ state an edge
    key.

    Raises:
        ValueError: For a bool, a negative number, a float with a
            fraction, an infinity, a NaN, any other text and any other
            value.
    """
    kind = type(value)
    if kind is int:
        key: int = value
    elif kind is str and value.isdecimal():
        try:
            return int(value)  # decimal digits state no negative number
        except ValueError:  # more digits than int() converts
            return decimal_int(value)
    elif isinstance(value, bool):
        raise _refused("a boolean")
    else:
        key = _converted(value)
    if key < 0:
        raise _refused("a negative number")
    return key
