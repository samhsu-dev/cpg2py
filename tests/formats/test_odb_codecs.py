"""Tests of the codecs of OverflowDB files (cpg2py._formats._lzf and
_msgpack).

test_lzf_expand_literal_and_back_reference:
    A literal run copies bytes; a back reference copies earlier
    output, also when it overlaps the bytes it produces and when its
    length takes the extra length byte.
test_lzf_expand_broken_stream_raises_format_error:
    A stream that ends inside a run, refers before the start of the
    output or expands to another size is rejected.
test_msgpack_value_decodes_each_type:
    Every MessagePack type that OverflowDB records may hold decodes to
    its Python value.
test_msgpack_value_reads_values_in_sequence:
    Successive calls read successive values, and done reports the end.
test_msgpack_value_broken_data_raises_format_error:
    Truncated data, an extension type, a non-UTF-8 string and a
    container map key are rejected.
"""

from __future__ import annotations

import struct
from typing import Any

import pytest

from cpg2py._exceptions import FormatError
from cpg2py._formats import _lzf
from cpg2py._formats._msgpack import Unpacker


@pytest.mark.parametrize(
    ("stream", "expected"),
    [
        (b"", b""),
        (b"\x02abc", b"abc"),
        # literal "ab", then length 2 + 2 at distance 2
        (b"\x01ab\x40\x01", b"ababab"),
        # literal "a", then length 7 + 3 + 2 at distance 1, overlapping
        (b"\x00a\xe0\x03\x00", b"a" * 13),
    ],
)
def test_lzf_expand_literal_and_back_reference(stream: bytes, expected: bytes) -> None:
    assert _lzf.expand(stream, len(expected)) == expected


@pytest.mark.parametrize(
    ("stream", "size", "message"),
    [
        (b"\x05ab", 6, "literal run"),
        (b"\x00a\x40", 4, "past the end"),
        (b"\x00a\x40\x05", 5, "before the start"),
        (b"\x02abc", 4, "3 bytes instead of 4"),
    ],
)
def test_lzf_expand_broken_stream_raises_format_error(
    stream: bytes, size: int, message: str
) -> None:
    with pytest.raises(FormatError, match=message):
        _lzf.expand(stream, size)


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
    ],
)
def test_msgpack_value_decodes_each_type(data: bytes, expected: Any) -> None:
    unpacker = Unpacker(data)

    assert unpacker.value() == expected
    assert unpacker.done()


def test_msgpack_value_reads_values_in_sequence() -> None:
    unpacker = Unpacker(b"\x01\xa1x\x90")

    assert not unpacker.done()
    assert [unpacker.value(), unpacker.value(), unpacker.value()] == [1, "x", []]
    assert unpacker.done()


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
    ],
)
def test_msgpack_value_broken_data_raises_format_error(
    data: bytes, message: str
) -> None:
    with pytest.raises(FormatError, match=message):
        Unpacker(data).value()
