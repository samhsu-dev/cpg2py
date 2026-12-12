"""The edge key check."""

from __future__ import annotations

from operator import index
from typing import Any

from .._decimal import decimal_int


def _refused(what: str) -> ValueError:
    return ValueError(f"an edge key is a non-negative integer, not {what}")


def edge_key(value: Any) -> int:
    """Return the non-negative integer stated by an edge key."""
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str):
        try:
            return decimal_int(value)
        except ValueError:
            raise _refused(f"the text {value[:40]!r}") from None
    if isinstance(value, bool):
        raise _refused("a boolean")
    if isinstance(value, float):
        raise _refused(repr(value))
    try:
        key = index(value)
    except TypeError:
        raise _refused(f"a value of type {type(value).__name__}") from None
    if key < 0:
        raise _refused("a negative number")
    return key
