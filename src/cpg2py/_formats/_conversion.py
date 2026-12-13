"""Error conversion for file readers.

Graph file readers and schema file readers share this conversion.
"""

from __future__ import annotations

from typing import Self

# The errors that code reading a parsed document raises for a missing
# key or a value of the wrong type.
_READ_ERRORS = (KeyError, TypeError, ValueError, AttributeError)


class ErrorConversion:
    """A context manager for converting errors.

    For a missing key or a value of the wrong type in the block, it
    raises the error returned by converted. Every other error leaves the
    block unchanged.
    """

    def __enter__(self) -> Self:
        return self

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, _READ_ERRORS):
            converted = self.converted(error)
            if converted is not None:
                raise converted from error

    def converted(self, error: Exception) -> Exception | None:
        """Return the replacement for error.

        Return None to leave error unchanged.
        """
        raise NotImplementedError
