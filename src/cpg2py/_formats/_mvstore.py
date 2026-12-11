"""A read-only decoder of H2 MVStore files (file format 1, as H2
1.4.200 writes them for OverflowDB).

Layout:

- The file is a sequence of ``BLOCK``-byte blocks. Blocks 0 and 1 are
  file headers, each a text line ``H:2,block:<hex>,...``.
- A chunk starts at a block boundary with a text chunk header
  ``chunk:<hex id>,block:<hex>,len:<hex blocks>,...,root:<hex>,
  version:<hex>`` and ends with a chunk footer ``chunk:<hex id>,
  block:<hex>,version:<hex>,fletcher:<hex>`` in its last 128 bytes.
  ``root`` of the newest chunk is the page position of the meta map.
- A page position packs the chunk id (bits 38 and up), the byte offset
  of the page in its chunk (bits 6 to 37), a length code (bits 1 to 5)
  and the page type (bit 0: 1 for an inner page).
- A page holds an int32 length, an int16 check value, the map id and
  the key count as variable-length ints and a type byte (bit 0 inner
  page, bit 1 compressed with LZF, bits 1 and 2 compressed with
  Deflate in a zlib stream). An inner page follows with key count + 1
  int64 child positions and key count + 1 variable-length descendant
  counts. A compressed page follows with the variable-length int by
  which the bytes grow, then the compressed rest, which expands to
  exactly its length plus that growth. The rest holds the keys and,
  for a leaf page, the values. A page tree reaches each page once.
- The meta map holds strings: ``name.<name>`` gives the hexadecimal
  map id of a map, ``root.<hex id>`` the hexadecimal page position of
  its root page.

Every integer is big-endian; a variable-length int holds 7 bits per
byte, low bits first, with the high bit set when another byte follows.
"""

from __future__ import annotations

import struct
import zlib
from typing import Any, Callable, Iterator

from .._exceptions import FormatError
from . import _lzf

BLOCK = 4096
"""The block size, also the size of each file header."""
MAGIC = b"H:2,"
"""The first bytes of an MVStore file."""

_FOOTER = 128
_PAGE_INNER = 1
_PAGE_COMPRESSED = 2
_PAGE_DEFLATE = 6
_CHUNK_SHIFT = 38
_OFFSET_SHIFT = 6
_OFFSET_MASK = 0xFFFFFFFF
_PAGE_HEAD = 7  # int32 length, int16 check, at least 1 byte map id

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
    """A read position in a byte string up to an end offset (the end of
    the string when None), with the MVStore primitive decoders. Every
    decoder raises FormatError with an empty path when the value runs
    past the end offset."""

    def __init__(self, data: bytes, at: int = 0, end: int | None = None) -> None:
        self.data = data
        self.at = at
        self.end = len(data) if end is None else end

    def take(self, n: int) -> bytes:
        """Return the next n bytes."""
        end = self.at + n
        if end > self.end:
            raise FormatError("", f"MVStore data ends inside a value at {self.at}")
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
        """Return the next count UTF-16 code units, each stored in one
        to three bytes as in UTF-8."""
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
    """Decode one key or value of the string data type: the length in
    UTF-16 code units, then the code units."""
    return buf.chars(buf.var_int())


def object_value(buf: Buffer) -> Any:
    """Decode one key or value of the object data type: a type tag,
    then the value. Covers null, booleans, int and long values, strings
    and byte arrays, the types OverflowDB stores.

    Raises:
        FormatError: For any other type tag, with an empty path.
    """
    tag = buf.byte()
    if _INT_0_15 <= tag < _LONG_0_7:
        return tag - _INT_0_15
    if _LONG_0_7 <= tag < _STRING_0_15:
        return tag - _LONG_0_7
    if _STRING_0_15 <= tag < _BYTES_0_15:
        return buf.chars(tag - _STRING_0_15)
    if _BYTES_0_15 <= tag < _BYTES_0_15 + 16:
        return buf.take(tag - _BYTES_0_15)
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
        kind = buf.byte()
        if kind != _BYTE_CLASS:
            raise FormatError("", f"MVStore array of class id {kind}")
        return buf.take(buf.var_int())
    if tag in (_NULL, _FALSE, _TRUE):
        return None if tag == _NULL else tag == _TRUE
    raise FormatError("", f"MVStore object type tag {tag} at {buf.at - 1}")


def _fields(text: bytes) -> dict[str, str]:
    """Parse a header line ``key:value,key:value`` up to its end."""
    line = text.split(b"\n", 1)[0].rstrip(b"\x00 ")
    result: dict[str, str] = {}
    for part in line.decode("ascii", "replace").split(","):
        key, sep, value = part.partition(":")
        if sep:
            result[key] = value
    return result


def _check_value(x: int) -> int:
    return ((x >> 16) ^ x) & 0xFFFF


def _hex(text: str, what: str) -> int:
    """Parse the hexadecimal number text of the meta map entry what."""
    try:
        return int(text, 16)
    except ValueError:
        raise FormatError("", f"meta map {what}: {text!r} is not hexadecimal") from None


def _inflate(packed: bytes, size: int, start: int) -> bytes:
    """Return the size bytes that the zlib stream packed of the page at
    offset start expands to, producing at most size + 1 bytes."""
    inflater = zlib.decompressobj()
    try:
        body = inflater.decompress(packed, size + 1)
    except zlib.error as error:
        raise FormatError("", f"page at {start}: {error}") from None
    if len(body) != size or not inflater.eof:
        raise FormatError(
            "", f"page at {start} expands to other than its stated {size} bytes"
        )
    return body


class MVStore:
    """The maps of one MVStore file held in memory.

    Raises:
        FormatError: With an empty path, when the data has no MVStore
            file header, holds no complete chunk, or a page breaks the
            layout.
    """

    def __init__(self, data: bytes) -> None:
        if not data.startswith(MAGIC):
            raise FormatError("", "no MVStore file header H:2,")
        self.data = data
        # Chunk id -> file offset of the chunk.
        self.chunks: dict[int, int] = {}
        # (version, meta map root) of the newest complete chunk.
        newest: tuple[int, int] | None = None
        for at in range(2 * BLOCK, len(data), BLOCK):
            chunk = self._chunk_at(at)
            if chunk is None:
                continue
            chunk_id, version, root = chunk
            self.chunks[chunk_id] = at
            if newest is None or version > newest[0]:
                newest = version, root
        if newest is None:
            raise FormatError("", "MVStore file holds no complete chunk")
        meta_id = 0
        self.meta: dict[str, str] = dict(
            self.entries(newest[1], meta_id, string_value, string_value)
        )

    def _chunk_at(self, at: int) -> tuple[int, int, int] | None:
        """Return (chunk id, version, meta map root) of a complete chunk
        at offset at: a header whose block is at, and a footer with the
        same id and version at the end of its blocks."""
        if not self.data.startswith(b"chunk:", at):
            return None
        head = _fields(self.data[at : at + BLOCK])
        try:
            if int(head["block"], 16) * BLOCK != at:
                return None
            end = at + int(head["len"], 16) * BLOCK
            found = (
                int(head["chunk"], 16),
                int(head["version"], 16),
                int(head["root"], 16),
            )
            foot = _fields(self.data[end - _FOOTER : end])
        except (KeyError, ValueError):
            return None
        if foot.get("chunk") != head["chunk"] or foot.get("version") != head["version"]:
            return None
        return found

    def map_id(self, name: str) -> int | None:
        """Return the id of the map name, or None when the file has no
        such map.

        Raises:
            FormatError: With an empty path, when the meta map gives an
                id that is not hexadecimal.
        """
        found = self.meta.get(f"name.{name}")
        return None if found is None else _hex(found, f"name.{name}")

    def read_map(
        self, name: str, keys: Decoder, values: Decoder
    ) -> Iterator[tuple[Any, Any]]:
        """Yield every (key, value) of the map name in key order; none
        when the file has no such map or the map is empty."""
        map_id = self.map_id(name)
        if map_id is None:
            return
        entry = f"root.{map_id:x}"
        root = _hex(self.meta.get(entry, "0"), entry)
        if root:
            yield from self.entries(root, map_id, keys, values)

    def entries(
        self, pos: int, map_id: int, keys: Decoder, values: Decoder
    ) -> Iterator[tuple[Any, Any]]:
        """Yield every (key, value) below the page at position pos of
        the map map_id, in key order.

        Raises:
            FormatError: With an empty path, when a page breaks the
                layout or the page tree reaches one page twice.
        """
        # Chunk id and offset of each page reached; the length code and
        # type bits of a position do not identify a page.
        seen: set[int] = set()
        stack = [pos]
        while stack:
            at = stack.pop()
            if at >> _OFFSET_SHIFT in seen:
                raise FormatError(
                    "", f"page position {at:x} occurs twice in map {map_id}"
                )
            seen.add(at >> _OFFSET_SHIFT)
            children, page = self._page(at, map_id, keys, values)
            stack.extend(reversed(children))
            yield from page

    def _page(
        self, pos: int, map_id: int, keys: Decoder, values: Decoder
    ) -> tuple[list[int], list[tuple[Any, Any]]]:
        """Return the child positions of an inner page, or the entries
        of a leaf page."""
        chunk_id = pos >> _CHUNK_SHIFT
        offset = (pos >> _OFFSET_SHIFT) & _OFFSET_MASK
        base = self.chunks.get(chunk_id)
        if base is None:
            raise FormatError("", f"page position {pos:x} names no chunk")
        start = base + offset
        length = Buffer(self.data, start).unpack(">i")
        end = start + length
        if length < _PAGE_HEAD or end > len(self.data):
            raise FormatError("", f"page at {start} has length {length}")
        buf = Buffer(self.data, start + 4, end)
        check = buf.unpack(">H")
        expected = _check_value(chunk_id) ^ _check_value(offset)
        if check != expected ^ _check_value(length):
            raise FormatError("", f"page at {start} fails its check value")
        if buf.var_int() != map_id:
            raise FormatError("", f"page at {start} belongs to another map")
        count = buf.var_int()
        kind = buf.byte()
        inner = bool(kind & _PAGE_INNER)
        if inner != bool(pos & 1):
            raise FormatError("", f"page at {start}: type differs from its position")
        children: list[int] = []
        if inner:
            children = [buf.unpack(">q") for _ in range(count + 1)]
            for _ in range(count + 1):
                buf.var_int()
        if kind & _PAGE_COMPRESSED:
            grow = buf.var_int()
            packed = self.data[buf.at : end]
            size = len(packed) + grow
            if kind & _PAGE_DEFLATE == _PAGE_DEFLATE:
                body = _inflate(packed, size, start)
            else:
                body = _lzf.expand(packed, size)
            buf = Buffer(body)
        if inner:
            return children, []
        page_keys = [keys(buf) for _ in range(count)]
        return [], [(key, values(buf)) for key in page_keys]
