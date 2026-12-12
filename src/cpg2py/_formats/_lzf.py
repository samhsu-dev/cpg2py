"""The LZF codec of MVStore pages (H2 ``CompressLZF.expand``).

A stream is a sequence of runs. A control byte below 32 starts a
literal run of control + 1 bytes. Any other control byte starts a back
reference: its top 3 bits are the length - 2, with 7 meaning that the
next byte adds to it, and its low 5 bits with the next byte are the
distance - 1 back from the end of the output.
"""

from __future__ import annotations

from ._decode import DecodeError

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
    out = bytearray()
    at, end = 0, len(data)
    while at < end:
        at += 1
        if data[at - 1] < _LITERAL_MAX:
            at = _literal(data, at, out)
        else:
            at = _back_reference(data, at, out)
    if len(out) != size:
        raise DecodeError(f"LZF stream holds {len(out)} bytes instead of {size}")
    return bytes(out)


def _literal(data: bytes, at: int, out: bytearray) -> int:
    """Append the literal run whose control byte lies before offset at
    to out; return the offset after the run."""
    end = at + data[at - 1] + 1
    if end > len(data):
        raise DecodeError(f"LZF literal run past the end at {at}")
    out += data[at:end]
    return end


def _back_reference(data: bytes, at: int, out: bytearray) -> int:
    """Append the bytes of the back reference whose control byte lies
    before offset at to out; return the offset after the reference."""
    ctrl = data[at - 1]
    length = ctrl >> _LENGTH_SHIFT
    # The bytes after the control byte: a length byte when the length
    # is long, then the distance byte.
    if at + (2 if length == _LONG_LENGTH else 1) > len(data):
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
    return at
