"""Selection among property values."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def first_not_none(values: Iterable[Any]) -> Any | None:
    """Return the first value that is not None, else None."""
    return next((value for value in values if value is not None), None)
