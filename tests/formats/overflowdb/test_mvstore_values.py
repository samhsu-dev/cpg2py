"""Tests of the MVStore value decoders
(cpg2py._formats.overflowdb._mvstore_values).

test_mvstore_object_value_decodes_each_tag:
    Every object data type tag OverflowDB maps use decodes to its
    value, strings with one- to three-byte code units, and the value
    after it is read next.
test_mvstore_object_value_broken_data_raises_decode_error:
    An unused tag, an array of another class and truncated data are
    rejected.
"""

from __future__ import annotations

import struct
from typing import Any

import pytest

from cpg2py._formats.overflowdb._exceptions import DecodeError
from cpg2py._formats.overflowdb._mvstore_values import Buffer, object_value


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"\x40", 0),
        (b"\x4f", 15),
        (b"\x50", 0),
        (b"\x57", 7),
        (b"\x04\x90\x01", 144),
        (b"\x05\x2a", 42),
        (b"\x21\x05", -5),
        (b"\x23\x05", -5),
        (b"\x22" + struct.pack(">i", -7), -7),
        (b"\x24" + struct.pack(">q", 1 << 40), 1 << 40),
        (b"\x5bxyz", "xyz"),
        (b"\x0b\x02ab", "ab"),
        (b"\x5a\xc3\xa9\xe2\x82\xac", "é€"),
        (b"\x6a\x01\x02", b"\x01\x02"),
        (b"\x0e\x01\x02\x01\x02", b"\x01\x02"),
        (b"\x00", None),
        (b"\x01", False),
        (b"\x20", True),
    ],
)
def test_mvstore_object_value_decodes_each_tag(data: bytes, expected: Any) -> None:
    buf = Buffer(data + b"\x20")

    value = object_value(buf)

    assert value == expected
    assert type(value) is type(expected)
    assert object_value(buf) is True


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"\x07", "type tag 7"),
        (b"\x0e\x02", "class id 2"),
        (b"\x5bx", "ends inside"),
        (b"\x04\x80", "ends inside"),
    ],
)
def test_mvstore_object_value_broken_data_raises_decode_error(
    data: bytes, message: str
) -> None:
    with pytest.raises(DecodeError) as excinfo:
        object_value(Buffer(data))

    assert message in excinfo.value.args[0]
