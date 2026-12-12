"""The zstd codec of flatgraph arrays.

Python 3.14 and later ship ``compression.zstd``; earlier versions use
the ``zstandard`` package.
"""

from __future__ import annotations

import sys

from .._exceptions import FormatError

if sys.version_info >= (3, 14):  # pragma: no cover
    from compression import zstd as _std

    def _decompress(data: bytes, size: int) -> bytes:
        return _std.decompress(data)

    def compress(data: bytes) -> bytes:
        """Return one zstd frame holding data."""
        return _std.compress(data)

    _Error: type[Exception] = _std.ZstdError

else:
    import zstandard as _zs

    def _decompress(data: bytes, size: int) -> bytes:
        # max_output_size covers frames written without a content size.
        result: bytes = _zs.ZstdDecompressor().decompress(
            data, max_output_size=max(size, 1)
        )
        return result

    def compress(data: bytes) -> bytes:
        """Return one zstd frame holding data."""
        result: bytes = _zs.ZstdCompressor().compress(data)
        return result

    _Error = _zs.ZstdError


def decompress(data: bytes, size: int) -> bytes:
    """Return the content of the zstd frame data.

    Raises:
        FormatError: If data is not a zstd frame or its content is not
            size bytes long; the path is empty, and callers that know
            the file raise their own FormatError.
    """
    try:
        result = _decompress(data, size)
    except _Error as error:
        raise FormatError("", f"not a zstd frame: {error}") from error
    if len(result) != size:
        raise FormatError("", f"zstd frame holds {len(result)} bytes instead of {size}")
    return result
