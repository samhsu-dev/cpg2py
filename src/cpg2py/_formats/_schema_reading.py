"""The error conversion of reading a schema file
(``JoernSchema.from_json``)."""

from __future__ import annotations

from .._exceptions import SchemaError


class Reading:
    """Context manager that raises a missing key or a malformed entry
    that its block meets in a schema file as a SchemaError.

    Attributes:
        element: Set by the block to the element it reads, which the
            error names.
    """

    def __init__(self) -> None:
        self.element = "schema"

    def __enter__(self) -> Reading:
        return self

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, KeyError):
            raise SchemaError([f"{self.element}: missing key {error}"]) from error
        if isinstance(error, (ValueError, TypeError, AttributeError)):
            raise SchemaError([f"{self.element}: malformed entry: {error}"]) from error
