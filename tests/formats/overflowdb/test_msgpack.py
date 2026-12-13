"""Tests of the MessagePack reader of OverflowDB records
(cpg2py._formats.overflowdb._msgpack).

test_msgpack_value_decodes_each_type:
    Every MessagePack type that OverflowDB records may hold decodes to
    its Python value, also arrays nested MAX_DEPTH deep, and the value
    after it is read next.
test_msgpack_value_reads_values_in_sequence:
    Successive calls read successive values up to the end of the data.
test_msgpack_value_broken_data_raises_decode_error:
    Truncated data, an extension type, a non-UTF-8 string, a container
    map key and arrays or maps nested deeper than MAX_DEPTH are
    rejected.
"""

from __future__ import annotations

import struct
from typing import Any

import pytest

from cpg2py._formats.overflowdb._exceptions import DecodeError
from cpg2py._formats.overflowdb._msgpack import MAX_DEPTH, Unpacker


def _nested(depth: int) -> Any:
    """1 inside depth one-element lists."""
    value: Any = 1
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"\x05", 5),
        (b"\xff", -1),
        (b"\xc0", None),
        (b"\xc2", False),
        (b"\xc3", True),
        (b"\xcc\xc8", 200),
        (b"\xcd\x01\x00", 256),
        (b"\xce\x00\x01\x00\x00", 65536),
        (b"\xcf" + struct.pack(">Q", 1 << 40), 1 << 40),
        (b"\xd0\x80", -128),
        (b"\xd1\x80\x00", -32768),
        (b"\xd2\x80\x00\x00\x00", -(1 << 31)),
        (b"\xd3" + struct.pack(">q", -(1 << 40)), -(1 << 40)),
        (b"\xca" + struct.pack(">f", 1.5), 1.5),
        (b"\xcb" + struct.pack(">d", 2.25), 2.25),
        (b"\xa3abc", "abc"),
        (b"\xd9\x02\xc3\xa9", "é"),
        (b"\xda\x00\x01x", "x"),
        (b"\xdb\x00\x00\x00\x01y", "y"),
        (b"\xc4\x02\x00\x01", b"\x00\x01"),
        (b"\xc5\x00\x01\x02", b"\x02"),
        (b"\xc6\x00\x00\x00\x00", b""),
        (b"\x92\x01\xa1a", [1, "a"]),
        (b"\xdc\x00\x01\x90", [[]]),
        (b"\xdd\x00\x00\x00\x00", []),
        (b"\x81\x01\xa1b", {1: "b"}),
        (b"\xde\x00\x01\xa1k\xc0", {"k": None}),
        (b"\xdf\x00\x00\x00\x00", {}),
        (b"\x91" * MAX_DEPTH + b"\x01", _nested(MAX_DEPTH)),
    ],
)
def test_msgpack_value_decodes_each_type(data: bytes, expected: Any) -> None:
    unpacker = Unpacker(data + b"\x01")

    value = unpacker.value()

    assert value == expected
    assert type(value) is type(expected)
    assert unpacker.value() == 1


def test_msgpack_value_reads_values_in_sequence() -> None:
    unpacker = Unpacker(b"\x01\xa1x\x90")

    assert [unpacker.value(), unpacker.value(), unpacker.value()] == [1, "x", []]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "ends inside"),
        (b"\xa3ab", "ends inside"),
        (b"\xcd\x01", "ends inside"),
        (b"\xd4\x01\x00", "type 0xd4"),
        (b"\xc1", "type 0xc1"),
        (b"\xa1\xff", "string"),
        (b"\x81\x90\x01", "key is a list"),
        (b"\x91" * (MAX_DEPTH + 1) + b"\x01", "nest deeper"),
        (b"\x81\x01" * (MAX_DEPTH + 1) + b"\x01", "nest deeper"),
        (b"\x91" * 5000 + b"\x01", "nest deeper"),
    ],
)
def test_msgpack_value_broken_data_raises_decode_error(
    data: bytes, message: str
) -> None:
    with pytest.raises(DecodeError) as excinfo:
        Unpacker(data).value()

    assert message in excinfo.value.args[0]
