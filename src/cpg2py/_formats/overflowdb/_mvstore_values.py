"""Decoders of the keys and values of H2 MVStore maps (H2 1.4.200).

Every integer is big-endian; a variable-length int holds 7 bits per
byte, low bits first, with the high bit set when another byte follows.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from typing import Any

from ._exceptions import DecodeError

# ObjectDataType type tags of H2 1.4.200.
_NULL = 0
_FALSE = 1
_INT = 4
_LONG = 5
_STRING = 11
_ARRAY = 14
_TRUE = 32
_INT_NEGATIVE = 33
_INT_FIXED = 34
_LONG_NEGATIVE = 35
_LONG_FIXED = 36
_INT_0_15 = 64
_LONG_0_7 = 80
_STRING_0_15 = 88
_BYTES_0_15 = 104
_BYTE_CLASS = 1  # common class id of byte in an ObjectDataType array


class Buffer:
    """A read position in a byte string with MVStore primitive decoders.

    The end offset defaults to the end of the string when None. Every
    decoder raises DecodeError when the value runs past the end offset.
    """

    def __init__(self, data: bytes, at: int = 0, end: int | None = None) -> None:
        self.data = data
        self.at = at
        self.end = len(data) if end is None else end

    def take(self, n: int) -> bytes:
        """Return the next n bytes."""
        end = self.at + n
        if end > self.end:
            raise DecodeError(f"MVStore data ends inside a value at {self.at}")
        chunk = self.data[self.at : end]
        self.at = end
        return chunk

    def byte(self) -> int:
        """Return the next unsigned byte."""
        return self.take(1)[0]

    def unpack(self, fmt: str) -> Any:
        """Return the next value of the big-endian struct format fmt."""
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def var_int(self) -> int:
        """Return the next variable-length unsigned integer."""
        value = shift = 0
        while True:
            b = self.byte()
            value |= (b & 0x7F) << shift
            if b < 0x80:
                return value
            shift += 7

    def chars(self, count: int) -> str:
        """Return the next count UTF-16 code units.

        Each occupies one to three bytes as in UTF-8.
        """
        units: list[int] = []
        for _ in range(count):
            x = self.byte()
            if x >= 0xE0:
                x = ((x & 0x0F) << 12) | ((self.byte() & 0x3F) << 6)
                x |= self.byte() & 0x3F
            elif x >= 0x80:
                x = ((x & 0x1F) << 6) | (self.byte() & 0x3F)
            units.append(x)
        raw = struct.pack(f"<{len(units)}H", *units)
        return raw.decode("utf-16-le", "surrogatepass")


Decoder = Callable[[Buffer], Any]
"""Reads one key or value of a map from a Buffer."""


def string_value(buf: Buffer) -> str:
    """Decode one key or value of the string data type.

    The length in UTF-16 code units precedes the code units.
    """
    return buf.chars(buf.var_int())


def object_value(buf: Buffer) -> Any:
    """Decode one key or value of the object data type.

    A type tag precedes the value. OverflowDB stores null, booleans, int
    and long values, strings and byte arrays.

    Raises:
        DecodeError: For any other type tag.
    """
    tag = buf.byte()
    if _INT_0_15 <= tag < _BYTES_0_15 + 16:
        return _tagged_value(buf, tag)
    if tag in (_INT, _LONG):
        return buf.var_int()
    if tag in (_INT_NEGATIVE, _LONG_NEGATIVE):
        return -buf.var_int()
    if tag == _INT_FIXED:
        return buf.unpack(">i")
    if tag == _LONG_FIXED:
        return buf.unpack(">q")
    if tag == _STRING:
        return buf.chars(buf.var_int())
    if tag == _ARRAY:
        return _byte_array(buf)
    if tag in (_NULL, _FALSE, _TRUE):
        return None if tag == _NULL else tag == _TRUE
    raise DecodeError(f"MVStore object type tag {tag} at {buf.at - 1}")


def _tagged_value(buf: Buffer, tag: int) -> Any:
    """Decode a value whose type tag holds the value or its length.

    The value is an int or a long from 0, or a string or byte array of
    up to 15 items.
    """
    if tag < _LONG_0_7:
        return tag - _INT_0_15
    if tag < _STRING_0_15:
        return tag - _LONG_0_7
    if tag < _BYTES_0_15:
        return buf.chars(tag - _STRING_0_15)
    return buf.take(tag - _BYTES_0_15)


def _byte_array(buf: Buffer) -> bytes:
    """Decode an array from its class id, length and items.

    Raise DecodeError unless it is a byte array.
    """
    kind = buf.byte()
    if kind != _BYTE_CLASS:
        raise DecodeError(f"MVStore array of class id {kind}")
    return buf.take(buf.var_int())
