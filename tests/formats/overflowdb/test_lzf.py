"""Tests of the LZF expansion of OverflowDB files
(cpg2py._formats.overflowdb._lzf).

test_lzf_expand_literal_and_back_reference:
    A literal run copies bytes; a back reference copies earlier
    output, also when it overlaps the bytes it produces and when its
    length takes the extra length byte.
test_lzf_expand_broken_stream_raises_decode_error:
    A stream that ends inside a run, refers before the start of the
    output or expands to another size is rejected.
"""

from __future__ import annotations

import pytest

from cpg2py._formats.overflowdb import _lzf
from cpg2py._formats.overflowdb._exceptions import DecodeError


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
def test_lzf_expand_broken_stream_raises_decode_error(
    stream: bytes, size: int, message: str
) -> None:
    with pytest.raises(DecodeError) as excinfo:
        _lzf.expand(stream, size)

    assert message in excinfo.value.args[0]
