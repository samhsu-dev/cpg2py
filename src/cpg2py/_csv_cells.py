"""The cell length that the csv module accepts while a file is read."""

from __future__ import annotations

import csv

# The largest limit that every platform's C long holds.
_LONGEST = 2**31 - 1


class LongCells:
    """Context manager whose block reads CSV cells of up to 2**31 - 1
    characters.

    The csv module refuses a cell longer than csv.field_size_limit,
    131072 characters by default, a limit it keeps per process and
    not per reader. The block raises that limit and the exit restores
    the limit found, so a block of another thread that ends first
    restores the default while this block still reads.
    """

    def __enter__(self) -> None:
        self.__found = csv.field_size_limit(_LONGEST)

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        csv.field_size_limit(self.__found)
