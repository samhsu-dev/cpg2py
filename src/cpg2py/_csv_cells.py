"""The cell length that the csv module accepts while a file is read."""

from __future__ import annotations

import csv
import threading

# The largest limit that every platform's C long holds.
_LONGEST = 2**31 - 1


class LongCells:
    """A context manager for reading long CSV cells.

    Its block can read cells of up to 2**31 - 1 characters.

    The csv module refuses a cell longer than csv.field_size_limit,
    131072 characters by default, a limit it keeps per process and
    not per reader. The blocks that run at one time are counted under
    one lock: the first to begin raises the limit and keeps the limit
    found, and the last to end restores it. A csv reader of the host
    program reads under the raised limit while a block runs.
    """

    _lock = threading.Lock()
    _running = 0
    _found = 0

    def __enter__(self) -> None:
        with LongCells._lock:
            if LongCells._running == 0:
                LongCells._found = csv.field_size_limit(_LONGEST)
            LongCells._running += 1

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        with LongCells._lock:
            LongCells._running -= 1
            if LongCells._running == 0:
                csv.field_size_limit(LongCells._found)
