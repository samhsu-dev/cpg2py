"""Selection among property values."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any


def first_not_none(
    get: Callable[[str], Any | None], names: Iterable[str]
) -> Any | None:
    """Return the first get(name) that is not None.

    Try names in order and return None if no call gives a value.
    """
    for name in names:
        value = get(name)
        if value is not None:
            return value
    return None
