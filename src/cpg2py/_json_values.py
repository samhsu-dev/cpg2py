"""The error of a value that the json module cannot write."""

from __future__ import annotations


class Serializing:
    """Context manager that raises the ValueError of the json module
    for a value that holds itself as the TypeError of a value that is
    not JSON-serializable. A UnicodeError of the file is kept."""

    def __enter__(self) -> None:
        return None

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, ValueError) and not isinstance(error, UnicodeError):
            raise TypeError(f"value is not JSON serializable: {error}") from error
