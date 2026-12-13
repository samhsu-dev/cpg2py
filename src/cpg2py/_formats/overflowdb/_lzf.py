"""The LZF codec of MVStore pages (H2 ``CompressLZF.expand``).

A stream is a sequence of runs. A control byte below 32 starts a
literal run of control + 1 bytes. Any other control byte starts a back
reference: its top 3 bits are the length - 2, with 7 meaning that the
next byte adds to it, and its low 5 bits with the next byte are the
distance - 1 back from the end of the output.
"""

from __future__ import annotations

from ._exceptions import DecodeError

_LITERAL_MAX = 32  # a control byte below it starts a literal run
_LENGTH_SHIFT = 5  # the length is the top 3 bits of the control byte
_LONG_LENGTH = 7  # the stored length to which the next byte adds
_MIN_LENGTH = 2  # the stored length is the length - 2
_DISTANCE_HIGH_MASK = 0x1F  # the low 5 bits of the control byte
_BYTE_BITS = 8  # the distance byte holds the low 8 bits


def expand(data: bytes, size: int) -> bytes:
    """Return the size bytes that the LZF stream data expands to.

    Raises:
        DecodeError: If data ends inside a run, a back reference points
            before the start of the output, or the output is not size
            bytes long.
    """
    # One function holds both kinds of run: a call per run adds to the
    # time of every page read.
    out = bytearray()
    at, end = 0, len(data)
    while at < end:
        ctrl = data[at]
        at += 1
        if ctrl < _LITERAL_MAX:
            run = ctrl + 1
            if at + run > end:
                raise DecodeError(f"LZF literal run past the end at {at}")
            out += data[at : at + run]
            at += run
            continue
        length = ctrl >> _LENGTH_SHIFT
        # The bytes after the control byte: a length byte when the
        # length is long, then the distance byte.
        if at + (2 if length == _LONG_LENGTH else 1) > end:
            raise DecodeError(f"LZF back reference past the end at {at}")
        if length == _LONG_LENGTH:
            length += data[at]
            at += 1
        length += _MIN_LENGTH
        high = (ctrl & _DISTANCE_HIGH_MASK) << _BYTE_BITS
        start = len(out) - high - data[at] - 1
        at += 1
        if start < 0:
            raise DecodeError(f"LZF back reference before the start at {at}")
        for i in range(start, start + length):
            out.append(out[i])
    if len(out) != size:
        raise DecodeError(f"LZF stream holds {len(out)} bytes instead of {size}")
    return bytes(out)
