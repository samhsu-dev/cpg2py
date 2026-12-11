"""A read-only decoder of H2 MVStore files, as OverflowDB writes them.

Layout (H2 MVStore file format 1):

- Two file header blocks of ``BLOCK`` bytes, each a text line
  ``H:2,block:<hex>,blockSize:1000,chunk:<hex>,...,version:<hex>``
  naming the block of the newest chunk.
- Chunks, each starting with a text chunk header
  ``chunk:<hex>,block:<hex>,len:<hex>,...,root:<hex>,version:<hex>``
  whose ``root`` is the page position of the root page of the meta map.
- Pages inside a chunk. A page position packs the chunk id (bits 38
  and up), the byte offset in the chunk (bits 6 to 37), a length code
  (bits 1 to 5) and the page type (bit 0: 1 for an inner page).
- A page holds: an int32 length, an int16 check value, the map id and
  the key count as variable-length ints, a type byte (bit 0 inner
  page, bit 1 compressed, bits 1 and 2 compressed with Deflate), then
  for an inner page key count + 1 int64 child positions and key count
  + 1 variable-length descendant counts, then for a compressed page
  the variable-length growth of the compressed bytes, then the keys
  and, for a leaf page, the values.
- The meta map (strings to strings) names each map: ``name.<name>``
  holds the hexadecimal map id, ``root.<hex id>`` the hexadecimal
  position of its root page.

A key or value decoder reads one key or value from a ``Buffer``.
"""

from __future__ import annotations

import struct
import zlib
from typing import Any, Callable, Iterator

from .._exceptions import FormatError
from . import _lzf

BLOCK = 4096
"""The block size of the file and the size of each file header."""
MAGIC = b"H:2,"

_PAGE_INNER = 1
_PAGE_COMPRESSED = 2
_PAGE_DEFLATE = 6
_CHUNK_SHIFT = 38
_OFFSET_SHIFT = 6
_OFFSET_MASK = 0xFFFFFFFF


class Buffer:
    """A read position in a byte string, with the MVStore primitive
    decoders."""

    def __init__(self, data: bytes, at: int = 0) -> None:
        self.data = data
        self.at = at

    def take(self, n: int) -> bytes:
        """Return the next n bytes."""
        end = self.at + n
        if n < 0 or end > len(self.data):
            raise FormatError("", f"MVStore data ends inside a value at {self.at}")
        chunk = self.data[self.at : end]
        self.at = end
        return chunk

    def byte(self) -> int:
        """Return the next unsigned byte."""
        return self.take(1)[0]

    def unpack(self, fmt: str) -> Any:
        """Return the next big-endian value of the struct format fmt."""
        return struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]

    def var_int(self) -> int:
        """Return the next variable-length unsigned integer: 7 bits per
        byte, low bits first, high bit set when another byte follows."""
        value = shift = 0
        while True:
            b = self.byte()
            value |= (b & 0x7F) << shift
            if b < 0x80:
                return value
            shift += 7

    def string(self) -> str:
        """Return the next string: its length in UTF-16 code units as a
        variable-length int, then each code unit in one to three bytes
        as in UTF-8."""
        units: list[int] = []
        for _ in range(self.var_int()):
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


def _fields(text: bytes) -> dict[str, str]:
    """Parse a header line ``key:value,key:value`` up to its end."""
    line = text.split(b"\n", 1)[0].rstrip(b"\x00 ").decode("ascii", "replace")
    result: dict[str, str] = {}
    for part in line.split(","):
        key, sep, value = part.partition(":")
        if sep:
            result[key] = value
    return result


def string_decoder(buf: Buffer) -> str:
    """Decode one key or value of a map with the string data type."""
    return buf.string()


class MVStore:
    """The maps of one MVStore file."""

    def __init__(self, data: bytes) -> None:
        if not data.startswith(MAGIC):
            raise FormatError("", "no MVStore file header H:2,")
        self.data = data
        self.chunks: dict[int, int] = {}
        chunk = self._newest_chunk()
        try:
            root = int(chunk["root"], 16)
        except (KeyError, ValueError) as error:
            raise FormatError("", f"chunk header without root: {chunk}") from error
        self.meta: dict[str, str] = dict(
            self.entries(root, string_decoder, string_decoder)
        )

    def _newest_chunk(self) -> dict[str, str]:
        best: dict[str, str] | None = None
        for header_at in (0, BLOCK):
            header = _fields(self.data[header_at : header_at + BLOCK])
            if "block" not in header:
                continue
            chunk = self._chunk_at(int(header["block"], 16) * BLOCK)
            if chunk is not None and (
                best is None or int(chunk["version"], 16) > int(best["version"], 16)
            ):
                best = chunk
        if best is None:
            raise FormatError("", "no chunk header at the block the header names")
        return best

    def _chunk_at(self, at: int) -> dict[str, str] | None:
        fields = _fields(self.data[at : at + BLOCK])
        if not {"chunk", "block", "version", "root"} <= fields.keys():
            return None
        self.chunks[int(fields["chunk"], 16)] = at
        return fields

    def chunk_start(self, chunk_id: int) -> int:
        """Return the file offset of the chunk chunk_id."""
        at = self.chunks.get(chunk_id)
        if at is None:
            info = self.meta.get(f"chunk.{chunk_id:x}") if hasattr(self, "meta") else None
            if info is None:
                raise FormatError("", f"page position names unknown chunk {chunk_id}")
            at = int(_fields(info.encode("ascii"))["block"], 16) * BLOCK
            self.chunks[chunk_id] = at
        return at

    def map_root(self, name: str) -> int | None:
        """Return the root page position of the map name, or None when
        the file has no such map or the map is empty."""
        map_id = self.meta.get(f"name.{name}")
        if map_id is None:
            return None
        root = self.meta.get(f"root.{map_id}")
        if root is None:
            return None
        pos = int(root, 16)
        return pos or None

    def read_map(self, name: str, keys: Decoder, values: Decoder) -> Iterator[tuple[Any, Any]]:
        """Yield every (key, value) of the map name in key order."""
        root = self.map_root(name)
        if root is not None:
            yield from self.entries(root, keys, values)

    def entries(self, pos: int, keys: Decoder, values: Decoder) -> Iterator[tuple[Any, Any]]:
        """Yield every (key, value) below the page at position pos."""
        stack = [pos]
        while stack:
            children, page = self._page(stack.pop(), keys, values)
            stack.extend(reversed(children))
            yield from page

    def _page(
        self, pos: int, keys: Decoder, values: Decoder
    ) -> tuple[list[int], list[tuple[Any, Any]]]:
        """Return the child positions of an inner page, or the entries
        of a leaf page."""
        chunk_id = pos >> _CHUNK_SHIFT
        offset = (pos >> _OFFSET_SHIFT) & _OFFSET_MASK
        start = self.chunk_start(chunk_id) + offset
        buf = Buffer(self.data, start)
        length = buf.unpack(">i")
        end = start + length
        if length < 7 or end > len(self.data):
            raise FormatError("", f"page at {start} has length {length}")
        buf.take(2)
        buf.var_int()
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
                body = zlib.decompress(packed, -15)
            else:
                body = _lzf.expand(packed, size)
            buf = Buffer(body)
        if inner:
            return children, []
        page_keys = [keys(buf) for _ in range(count)]
        return [], [(key, values(buf)) for key in page_keys]
