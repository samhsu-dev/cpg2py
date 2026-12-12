"""Tests of the target file of the flatgraph writer
(cpg2py._formats._flatgraph_writer).

test_flatgraph_write_unwritable_target_raises_os_error:
    A missing target folder raises OSError and leaves no file.
test_flatgraph_write_directory_target_raises_and_leaves_no_temp:
    A target that is a directory raises OSError after the temporary
    file exists; the target is unchanged and no temporary file stays.
"""

from __future__ import annotations

import errno
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats.schema import JoernSchema


def test_flatgraph_write_unwritable_target_raises_os_error(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: Callable[..., Any],
) -> None:
    target = tmp_path / "missing" / "cpg.bin"

    with pytest.raises(OSError) as excinfo:
        write_flatgraph(tiny, target, schema)

    assert excinfo.value.errno == errno.ENOENT
    assert not target.parent.exists()


def test_flatgraph_write_directory_target_raises_and_leaves_no_temp(
    tiny: Storage,
    tmp_path: Path,
    schema: JoernSchema,
    write_flatgraph: Callable[..., Any],
) -> None:
    target = tmp_path / "cpg.bin"
    target.mkdir()
    (target / "kept").write_text("x")

    with pytest.raises(OSError) as excinfo:
        write_flatgraph(tiny, target, schema)

    assert excinfo.value.errno == errno.EISDIR
    assert [p.name for p in target.iterdir()] == ["kept"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cpg.bin"]
