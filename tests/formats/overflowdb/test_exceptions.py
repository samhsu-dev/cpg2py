"""Tests of DecodeError (cpg2py._formats.overflowdb._exceptions).

test_overflowdb_read_codec_error_is_cause_of_format_error:
    The FormatError of a record a codec rejects carries the message of
    the codec's DecodeError and that error as its cause.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._exceptions import FormatError
from cpg2py._formats import overflowdb
from cpg2py._formats.overflowdb._exceptions import DecodeError
from cpg2py._formats.schema import JoernSchema


def test_overflowdb_read_codec_error_is_cause_of_format_error(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    write_cpg_bin: Callable[[Path, bytes], Path],
) -> None:
    path = write_cpg_bin(tmp_path, odb.graph({1: odb.pack(1, 1)}, {"CALL": 1}))

    with pytest.raises(FormatError) as caught:
        overflowdb.read(path, schema)

    assert caught.value.message.startswith("MessagePack data ends inside a value")
    assert isinstance(caught.value.__cause__, DecodeError)
