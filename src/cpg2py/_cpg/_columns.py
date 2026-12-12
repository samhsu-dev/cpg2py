"""Conversion of the property texts of a phpjoern CSV pair."""

from __future__ import annotations


def decimal(*texts: str) -> int | None:
    """Return the first text of decimal digits as an int, else None."""
    return next((int(text) for text in texts if text.isdecimal()), None)
