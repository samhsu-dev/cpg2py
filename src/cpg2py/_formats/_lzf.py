"""The LZF codec of MVStore pages (H2 ``CompressLZF.expand``).

A stream is a sequence of runs. A control byte below 32 starts a
literal run of control + 1 bytes. Any other control byte starts a back
reference: its top 3 bits are the length - 2, with 7 meaning that the
next byte adds to it, and its low 5 bits with the next byte are the
distance - 1 back from the end of the output.
"""

from __future__ import annotations

from .._exceptions import FormatError

_LITERAL_MAX = 32
_LONG_LENGTH = 7


def expand(data: bytes, size: int) -> bytes:
    """Return the size bytes that the LZF stream data expands to.

    Raises:
        FormatError: If data ends inside a run, a back reference points
            before the start of the output, or the output is not size
            bytes long; the path is empty, and callers that know the
            file raise their own FormatError.
    """
    out = bytearray()
    at, end = 0, len(data)
    try:
        while at < end:
            ctrl = data[at]
            at += 1
            if ctrl < _LITERAL_MAX:
                run = ctrl + 1
                if at + run > end:
                    raise FormatError("", f"LZF literal run past the end at {at}")
                out += data[at : at + run]
                at += run
                continue
            length = ctrl >> 5
            if length == _LONG_LENGTH:
                length += data[at]
                at += 1
            length += 2
            start = len(out) - ((ctrl & 0x1F) << 8) - data[at] - 1
            at += 1
            if start < 0:
                raise FormatError("", f"LZF back reference before the start at {at}")
            for i in range(start, start + length):
                out.append(out[i])
    except IndexError as error:
        raise FormatError("", "LZF back reference past the end") from error
    if len(out) != size:
        raise FormatError("", f"LZF stream holds {len(out)} bytes instead of {size}")
    return bytes(out)
