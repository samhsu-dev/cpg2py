"""Error conversion for schema files.

This conversion applies when reading a file with
``JoernSchema.from_json``.
"""

from __future__ import annotations

from typing import Any

from .._exceptions import SchemaError
from ._conversion import ErrorConversion


def typed(value: Any, types: type | tuple[type, ...]) -> Any:
    """Return value if it is an instance of types.

    Raise TypeError otherwise. The schema file layout specifies the
    allowed types.
    """
    if not isinstance(value, types):
        raise TypeError(f"{value!r} is a {type(value).__name__}")
    return value


class Reading(ErrorConversion):
    """A context manager for schema file errors.

    It raises SchemaError for a missing key or malformed entry in its
    block.

    Attributes:
        element: Set by the block to the element it reads, which the
            error names.
    """

    def __init__(self) -> None:
        self.element = "schema"

    def converted(self, error: Exception) -> SchemaError:
        """Return the SchemaError for error."""
        if isinstance(error, KeyError):
            return SchemaError([f"{self.element}: missing key {error}"])
        return SchemaError([f"{self.element}: malformed entry: {error}"])
