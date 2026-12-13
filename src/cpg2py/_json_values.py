"""The error of a value that the json module cannot write."""

from __future__ import annotations


class Serializing:
    """A context manager for JSON serialization errors.

    It converts the json module's ValueError for a value that holds
    itself to the TypeError for a value that is not JSON-serializable.
    It preserves a UnicodeError from the file.
    """

    def __enter__(self) -> None:
        return None

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, ValueError) and not isinstance(error, UnicodeError):
            raise TypeError(f"value is not JSON serializable: {error}") from error
