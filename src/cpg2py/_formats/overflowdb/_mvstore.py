"""A read-only decoder for H2 MVStore files.

It reads file format 1 as H2 1.4.200 writes it for OverflowDB.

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

import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from . import _lzf
from ._exceptions import DecodeError
from ._mvstore_values import Buffer, Decoder, string_value

BLOCK = 4096
"""The block size, also the size of each file header."""
MAGIC = b"H:2,"
"""The first bytes of an MVStore file."""

# Values of MVStore file format 1 (the module docstring gives the
# layout): the chunk footer length, the bits of the page type byte, and
# the bit positions of the chunk id and page offset in a page position.
_FOOTER = 128
_PAGE_INNER = 1
_PAGE_COMPRESSED = 2
_PAGE_DEFLATE = 6
_CHUNK_SHIFT = 38
_OFFSET_SHIFT = 6
_OFFSET_MASK = 0xFFFFFFFF
_POSITION_INNER = 1  # the bit of a page position that marks an inner page
_PAGE_HEAD = 7  # int32 length, int16 check, at least 1 byte map id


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
    except ValueError as error:
        raise DecodeError(f"meta map {what}: {text!r} is not hexadecimal") from error


def _inflate(packed: bytes, size: int, start: int) -> bytes:
    """Expand the zlib stream packed of the page at offset start.

    Return the size bytes it expands to, producing at most size + 1
    bytes.
    """
    inflater = zlib.decompressobj()
    try:
        body = inflater.decompress(packed, size + 1)
    except zlib.error as error:
        raise DecodeError(f"page at {start}: {error}") from error
    if len(body) != size or not inflater.eof:
        raise DecodeError(
            f"page at {start} expands to other than its stated {size} bytes"
        )
    return body


def _expanded(buf: Buffer, kind: int, start: int) -> Buffer:
    """Expand the rest of the compressed page at offset start.

    Return the expanded bytes for the page with type byte kind. The
    buffer buf holds the bytes after the child positions.
    """
    grow = buf.var_int()
    packed = buf.data[buf.at : buf.end]
    size = len(packed) + grow
    if kind & _PAGE_DEFLATE == _PAGE_DEFLATE:
        return Buffer(_inflate(packed, size, start))
    return Buffer(_lzf.expand(packed, size))


@dataclass(frozen=True)
class MapCodec:
    """How to read one map.

    Attributes:
        map_id: The id of the map, which each of its pages names.
        keys: Reads one key of the map.
        values: Reads one value of the map.
    """

    map_id: int
    keys: Decoder
    values: Decoder


def _chunk_at(data: bytes, at: int) -> tuple[int, int, int] | None:
    """Return (chunk id, version, meta map root) for a complete chunk.

    The header at offset ``at`` must name the block at that offset. The
    footer at the end of the chunk's blocks has the same id and version.
    """
    if not data.startswith(b"chunk:", at):
        return None
    head = _fields(data[at : at + BLOCK])
    try:
        if int(head["block"], 16) * BLOCK != at:
            return None
        end = at + int(head["len"], 16) * BLOCK
        found = (
            int(head["chunk"], 16),
            int(head["version"], 16),
            int(head["root"], 16),
        )
        foot = _fields(data[end - _FOOTER : end])
    except (KeyError, ValueError):
        return None
    if foot.get("chunk") != head["chunk"] or foot.get("version") != head["version"]:
        return None
    return found


def _complete_chunks(data: bytes) -> tuple[dict[int, int], int]:
    # Complete chunk offsets by id, and the newest meta map root.
    chunks: dict[int, int] = {}
    # (version, meta map root) of the newest complete chunk.
    newest: tuple[int, int] | None = None
    for at in range(2 * BLOCK, len(data), BLOCK):
        chunk = _chunk_at(data, at)
        if chunk is None:
            continue
        chunk_id, version, root = chunk
        chunks[chunk_id] = at
        if newest is None or version > newest[0]:
            newest = version, root
    if newest is None:
        raise DecodeError("MVStore file holds no complete chunk")
    return chunks, newest[1]


class MVStore:
    """The maps of one MVStore file held in memory.

    Attributes:
        data: The bytes of the file.
        chunks: File offset of each complete chunk by chunk id.
        meta: The entries of the meta map.
    """

    def __init__(
        self, data: bytes, chunks: dict[int, int], meta: dict[str, str]
    ) -> None:
        self.data = data
        self.chunks = chunks
        self.meta = meta

    @classmethod
    def parse(cls, data: bytes) -> MVStore:
        """Return the maps of the MVStore file with the bytes data.

        Raises:
            DecodeError: If the data has no MVStore file header, holds
                no complete chunk, or a page of the meta map breaks
                the layout.
        """
        if not data.startswith(MAGIC):
            raise DecodeError("no MVStore file header H:2,")
        chunks, root = _complete_chunks(data)
        meta_map = MapCodec(0, string_value, string_value)
        pages = cls(data, chunks, {})
        return cls(data, chunks, dict(pages.entries(root, meta_map)))

    def read_map(
        self, name: str, keys: Decoder, values: Decoder
    ) -> Iterator[tuple[Any, Any]]:
        """Return an iterator over the entries of map name in key order.

        Yield each (key, value) pair or nothing if the map is empty.

        Raises:
            DecodeError: If the file has no map name, or the meta map
                gives it an id or a root that is not hexadecimal;
                while iterating, as entries raises.
        """
        found = self.meta.get(f"name.{name}")
        if found is None:
            raise DecodeError(f"no map {name}")
        map_id = _hex(found, f"name.{name}")
        entry = f"root.{map_id:x}"
        root = _hex(self.meta.get(entry, "0"), entry)
        if not root:
            return iter(())
        return self.entries(root, MapCodec(map_id, keys, values))

    def entries(self, pos: int, codec: MapCodec) -> Iterator[tuple[Any, Any]]:
        """Yield each (key, value) below the page at position pos.

        Follow key order in the map of codec.

        Raises:
            DecodeError: If a page breaks the layout or the page tree
                reaches one page twice.
        """
        # Chunk id and offset of each page reached; the length code and
        # type bits of a position do not identify a page.
        seen: set[int] = set()
        stack = [pos]
        while stack:
            at = stack.pop()
            if at >> _OFFSET_SHIFT in seen:
                raise DecodeError(
                    f"page position {at:x} occurs twice in map {codec.map_id}"
                )
            seen.add(at >> _OFFSET_SHIFT)
            children, page = self._page(at, codec)
            stack.extend(reversed(children))
            yield from page

    def _page(
        self, pos: int, codec: MapCodec
    ) -> tuple[list[int], list[tuple[Any, Any]]]:
        """Return the contents of a page.

        Return child positions for an inner page or entries for a leaf
        page.
        """
        buf, start = self._checked_page(pos)
        if buf.var_int() != codec.map_id:
            raise DecodeError(f"page at {start} belongs to another map")
        count = buf.var_int()
        kind = buf.byte()
        inner = bool(kind & _PAGE_INNER)
        if inner != bool(pos & _POSITION_INNER):
            raise DecodeError(f"page at {start}: type differs from its position")
        children: list[int] = []
        if inner:
            children = [buf.unpack(">q") for _ in range(count + 1)]
            for _ in range(count + 1):
                buf.var_int()
        if kind & _PAGE_COMPRESSED:
            buf = _expanded(buf, kind, start)
        if inner:
            return children, []
        page_keys = [codec.keys(buf) for _ in range(count)]
        return [], [(key, codec.values(buf)) for key in page_keys]

    def _checked_page(self, pos: int) -> tuple[Buffer, int]:
        """Return the bytes and file offset of the page at position pos.

        Skip the length and check value in the returned bytes.
        """
        chunk_id = pos >> _CHUNK_SHIFT
        offset = (pos >> _OFFSET_SHIFT) & _OFFSET_MASK
        base = self.chunks.get(chunk_id)
        if base is None:
            raise DecodeError(f"page position {pos:x} names no chunk")
        start = base + offset
        length = Buffer(self.data, start).unpack(">i")
        end = start + length
        if length < _PAGE_HEAD or end > len(self.data):
            raise DecodeError(f"page at {start} has length {length}")
        buf = Buffer(self.data, start + 4, end)
        check = buf.unpack(">H")
        expected = _check_value(chunk_id) ^ _check_value(offset)
        if check != expected ^ _check_value(length):
            raise DecodeError(f"page at {start} fails its check value")
        return buf, start
