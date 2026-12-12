"""Tests of the zstd codec (cpg2py._formats._zstd).

test_zstd_compress_then_decompress_returns_data:
    decompress of compress gives the original bytes, also empty ones.
test_zstd_decompress_wrong_size_raises_format_error:
    A frame whose content size differs from the given size is rejected.
test_zstd_decompress_not_a_frame_raises_format_error:
    Bytes that are no zstd frame are rejected.
"""

from __future__ import annotations

import pytest

from cpg2py._exceptions import FormatError
from cpg2py._formats import _zstd


@pytest.mark.parametrize(
    "data",
    [
        b"",  # empty array of a flatgraph entry
        b"FLT GRPH" * 100,  # repetitive bytes
    ],
)
def test_zstd_compress_then_decompress_returns_data(data: bytes) -> None:
    assert _zstd.decompress(_zstd.compress(data), len(data)) == data


def test_zstd_decompress_wrong_size_raises_format_error() -> None:
    frame = _zstd.compress(b"abcdef")

    with pytest.raises(FormatError) as excinfo:
        _zstd.decompress(frame, 5)

    assert excinfo.value.message == "zstd frame holds 6 bytes instead of 5"


def test_zstd_decompress_not_a_frame_raises_format_error() -> None:
    with pytest.raises(FormatError) as excinfo:
        _zstd.decompress(b"not a zstd frame", 16)

    assert excinfo.value.message.startswith("not a zstd frame")
