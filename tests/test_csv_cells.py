"""Tests of the CSV cell length limit (cpg2py._csv_cells).

test_long_cells_block_reads_while_another_thread_ends_its_block:
    Two threads run a LongCells block at one time; the one that ends
    last still reads a cell of 131073 characters after the other has
    ended, and then csv.field_size_limit has the value it had before
    the first block began.
test_long_cells_block_that_raises_restores_the_limit:
    A block left by an exception restores the limit found.
"""

from __future__ import annotations

import csv
import threading

import pytest

from cpg2py._csv_cells import LongCells

_WAIT = 10.0
_CELL = "a" * 131073


class _Reader(threading.Thread):
    """A thread that begins a LongCells block, waits inside it until
    it is released, and then reads one long cell."""

    def __init__(self) -> None:
        super().__init__()
        self.begun = threading.Event()
        self.release = threading.Event()
        self.read: list[str] = []
        self.limits: list[int] = []

    def run(self) -> None:
        with LongCells():
            self.begun.set()
            self.release.wait(_WAIT)
            self.limits.append(csv.field_size_limit())
            self.read.extend(next(csv.reader([_CELL])))


def test_long_cells_block_reads_while_another_thread_ends_its_block() -> None:
    before = csv.field_size_limit()
    first, second = _Reader(), _Reader()

    first.start()
    assert first.begun.wait(_WAIT)
    second.start()
    assert second.begun.wait(_WAIT)
    first.release.set()
    first.join(_WAIT)
    second.release.set()
    second.join(_WAIT)

    assert first.read == [_CELL]
    assert second.read == [_CELL]
    assert second.limits == [2**31 - 1]
    assert csv.field_size_limit() == before


def test_long_cells_block_that_raises_restores_the_limit() -> None:
    before = csv.field_size_limit()

    with pytest.raises(KeyError) as excinfo, LongCells():
        raise KeyError("inside")

    assert excinfo.value.args == ("inside",)
    assert csv.field_size_limit() == before
