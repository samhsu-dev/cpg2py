"""Conversion of the property texts of a phpjoern CSV pair."""

from __future__ import annotations

from .._decimal import decimal_int, is_ascii_decimal


def decimal(*texts: str) -> int | None:
    """Return the first text of ASCII digits as an int, else None."""
    return next((decimal_int(text) for text in texts if is_ascii_decimal(text)), None)
