"""A MessagePack decoder for the node records of OverflowDB files.

It decodes nil, booleans, integers, floats, strings, binary data,
arrays and maps of the MessagePack specification; extension types do
not occur in OverflowDB records and are rejected. Arrays and maps nest
at most ``MAX_DEPTH`` levels deep, which bounds the recursion of the
decoder; a property map of an OverflowDB record holding a list of
arrays nests five levels deep.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from typing import Any

from ._exceptions import DecodeError

# Fixed-width types: first byte -> struct format of the value after it.
_FIXED = {
    0xCA: ">f",
    0xCB: ">d",
    0xCC: ">B",
    0xCD: ">H",
    0xCE: ">I",
    0xCF: ">Q",
    0xD0: ">b",
    0xD1: ">h",
    0xD2: ">i",
    0xD3: ">q",
}
# Sized types: first byte -> (struct format of the size, kind).
_SIZED = {
    0xC4: (">B", "bin"),
    0xC5: (">H", "bin"),
    0xC6: (">I", "bin"),
    0xD9: (">B", "str"),
    0xDA: (">H", "str"),
    0xDB: (">I", "str"),
    0xDC: (">H", "array"),
    0xDD: (">I", "array"),
    0xDE: (">H", "map"),
    0xDF: (">I", "map"),
}
# Types held in the first byte: the last first byte of each range, in
# rising order, and the bits of the first byte that hold the size.
_POSITIVE_FIXINT_LAST = 0x7F
_FIXMAP_LAST = 0x8F
_FIXARRAY_LAST = 0x9F
_FIXSTR_LAST = 0xBF
_NEGATIVE_FIXINT_FIRST = 0xE0
_FIX_COLLECTION_SIZE = 0x0F
_FIXSTR_SIZE = 0x1F
_BYTE_VALUES = 0x100  # a negative fixint is its first byte - 256
_NIL = 0xC0
_FALSE = 0xC2
_TRUE = 0xC3
MAX_DEPTH = 64
"""The deepest nesting of arrays and maps the decoder accepts."""


class Unpacker:
    """Reads MessagePack values one after another from a byte string."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.at = 0
        self._depth = 0
        self._kinds: dict[str, Callable[[int], Any]] = {
            "bin": self._bin,
            "str": self._str,
            "array": self._array,
            "map": self._map,
        }

    def value(self) -> Any:
        """Read the next value.

        Raises:
            DecodeError: If the data ends inside the value, a string is
                no UTF-8, the value has an extension or unused type, a
                map key is an array or a map, or arrays and maps nest
                deeper than MAX_DEPTH.
        """
        first = self._take(1)[0]
        if first <= _POSITIVE_FIXINT_LAST:
            return first
        if first >= _NEGATIVE_FIXINT_FIRST:
            return first - _BYTE_VALUES
        if first <= _FIXMAP_LAST:
            return self._map(first & _FIX_COLLECTION_SIZE)
        if first <= _FIXARRAY_LAST:
            return self._array(first & _FIX_COLLECTION_SIZE)
        if first <= _FIXSTR_LAST:
            return self._str(first & _FIXSTR_SIZE)
        return self._typed(first)

    def _typed(self, first: int) -> Any:
        """Read the rest of a value after its first byte.

        The first byte specifies only the type.
        """
        if first == _NIL:
            return None
        if first in (_FALSE, _TRUE):
            return first == _TRUE
        fmt = _FIXED.get(first)
        if fmt is not None:
            return self._unpack(fmt)
        sized = _SIZED.get(first)
        if sized is not None:
            size_fmt, kind = sized
            return self._kinds[kind](self._unpack(size_fmt))
        raise DecodeError(f"MessagePack type 0x{first:02x} at {self.at - 1}")

    def _take(self, n: int) -> bytes:
        end = self.at + n
        if end > len(self.data):
            raise DecodeError(f"MessagePack data ends inside a value at {self.at}")
        chunk = self.data[self.at : end]
        self.at = end
        return chunk

    def _unpack(self, fmt: str) -> Any:
        return struct.unpack(fmt, self._take(struct.calcsize(fmt)))[0]

    def _bin(self, n: int) -> bytes:
        return self._take(n)

    def _str(self, n: int) -> str:
        raw = self._take(n)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise DecodeError(f"MessagePack string: {error}") from error

    def _enter(self) -> None:
        """Count one more level of array or map nesting."""
        if self._depth >= MAX_DEPTH:
            raise DecodeError(
                f"MessagePack values nest deeper than {MAX_DEPTH} at {self.at}"
            )
        self._depth += 1

    def _array(self, n: int) -> list[Any]:
        self._enter()
        result = [self.value() for _ in range(n)]
        self._depth -= 1
        return result

    def _map(self, n: int) -> dict[Any, Any]:
        self._enter()
        result: dict[Any, Any] = {}
        for _ in range(n):
            key = self.value()
            if isinstance(key, (list, dict)):
                raise DecodeError(f"MessagePack map key is a list at {self.at}")
            result[key] = self.value()
        self._depth -= 1
        return result
