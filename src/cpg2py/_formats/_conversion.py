"""The error conversion that the readers of graph files and of schema
files share."""

from __future__ import annotations

from typing import TypeVar

_Self = TypeVar("_Self", bound="ErrorConversion")

# The errors that code reading a parsed document raises for a missing
# key or a value of the wrong type.
_READ_ERRORS = (KeyError, TypeError, ValueError, AttributeError)


class ErrorConversion:
    """Context manager that raises a missing key or a value of the
    wrong type that its block meets as the error converted returns for
    it. Every other error leaves the block as it is."""

    def __enter__(self: _Self) -> _Self:
        return self

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, _READ_ERRORS):
            converted = self.converted(error)
            if converted is not None:
                raise converted from error

    def converted(self, error: Exception) -> Exception | None:
        """Return the error to raise in place of error, or None to
        leave error as it is."""
        raise NotImplementedError
