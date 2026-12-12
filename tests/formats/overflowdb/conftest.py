"""Fixtures of the MVStore and OverflowDB reader tests: the sample
file and the encoders of constructed input."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest


@pytest.fixture(scope="session")
def tiny_odb_partial(data_dir: Path) -> Path:
    """OverflowDB file of tests/data/tiny-src by Joern 2.0.448 whose
    PHP AST pass failed: it holds the nodes of the passes that need no
    AST."""
    return data_dir / "tiny-odb-partial.bin"


def _check_value(x: int) -> int:
    return ((x >> 16) ^ x) & 0xFFFF


class OdbEncoder:
    """Encoders of the MVStore and OverflowDB layout, for constructed
    input to the readers. Strings are ASCII."""

    @staticmethod
    def var(n: int) -> bytes:
        """A variable-length unsigned int."""
        out = bytearray()
        while n >= 0x80:
            out.append(n & 0x7F | 0x80)
            n >>= 7
        out.append(n)
        return bytes(out)

    @staticmethod
    def text(s: str) -> bytes:
        """A key or value of the MVStore string data type."""
        return OdbEncoder.var(len(s)) + s.encode("ascii")

    @staticmethod
    def long(n: int) -> bytes:
        """A non-negative long of the MVStore object data type."""
        if n < 8:
            return bytes([80 + n])
        return b"\x05" + OdbEncoder.var(n)

    @staticmethod
    def integer(n: int) -> bytes:
        """A non-negative int of the MVStore object data type."""
        if n < 16:
            return bytes([64 + n])
        return b"\x04" + OdbEncoder.var(n)

    @staticmethod
    def string(s: str) -> bytes:
        """A string of the MVStore object data type."""
        if len(s) < 16:
            return bytes([88 + len(s)]) + s.encode("ascii")
        return b"\x0b" + OdbEncoder.text(s)

    @staticmethod
    def blob(data: bytes) -> bytes:
        """A byte array of the MVStore object data type."""
        if len(data) < 16:
            return bytes([104 + len(data)]) + data
        return b"\x0e\x01" + OdbEncoder.var(len(data)) + data

    @staticmethod
    def pack(*values: Any) -> bytes:
        """The MessagePack encoding of each value, concatenated."""
        return b"".join(OdbEncoder._packed(v) for v in values)

    @staticmethod
    def _packed(v: Any) -> bytes:
        if isinstance(v, list):
            return b"\xdc" + struct.pack(">H", len(v)) + OdbEncoder.pack(*v)
        if isinstance(v, dict):
            items = (OdbEncoder.pack(key, item) for key, item in v.items())
            return bytes([0x80 | len(v)]) + b"".join(items)
        if v is None:
            return b"\xc0"
        if isinstance(v, bool):
            return b"\xc3" if v else b"\xc2"
        if isinstance(v, int):
            return bytes([v]) if 0 <= v < 128 else b"\xd3" + struct.pack(">q", v)
        if isinstance(v, float):
            return b"\xcb" + struct.pack(">d", v)
        raw = v.encode()
        return b"\xd9" + bytes([len(raw)]) + raw

    @staticmethod
    def lzf(data: bytes) -> bytes:
        """An LZF stream of data, with back references of at least 3
        bytes found by a full search of the window."""
        out = bytearray()
        literal = bytearray()
        i = 0
        while i < len(data):
            best, distance = OdbEncoder._longest_match(data, i)
            if best < 3:
                literal.append(data[i])
                i += 1
                continue
            out += OdbEncoder._literal_runs(literal)
            literal.clear()
            out += OdbEncoder._back_reference(best - 2, distance)
            i += best
        return bytes(out + OdbEncoder._literal_runs(literal))

    @staticmethod
    def _longest_match(data: bytes, i: int) -> tuple[int, int]:
        # (length, distance - 1) of the longest match of the bytes at i.
        best = distance = 0
        for j in range(max(0, i - 8192), i):
            n = 0
            while n < 264 and i + n < len(data) and data[j + n] == data[i + n]:
                n += 1
            if n > best:
                best, distance = n, i - j - 1
        return best, distance

    @staticmethod
    def _literal_runs(literal: bytearray) -> bytes:
        out = bytearray()
        for at in range(0, len(literal), 32):
            run = literal[at : at + 32]
            out.append(len(run) - 1)
            out += run
        return bytes(out)

    @staticmethod
    def _back_reference(n: int, distance: int) -> bytes:
        if n < 7:
            return bytes([n << 5 | distance >> 8, distance & 0xFF])
        return bytes([7 << 5 | distance >> 8, n - 7, distance & 0xFF])


@dataclass(frozen=True)
class OdbPage:
    """One MVStore page to add to a chunk.

    Attributes:
        map_id: Identifier of the map the page belongs to.
        count: Number of keys.
        body: The keys and values.
        children: Page positions of the children; makes it an inner
            page.
        compress: "lzf" or "deflate"; None stores body as it is.
        misstate: Added to the growth a Deflate page states.
    """

    map_id: int
    count: int
    body: bytes
    children: list[int] | None = None
    compress: str | None = None
    misstate: int = 0

    def kind_and_tail(self) -> tuple[int, bytes]:
        """Return the page type byte and the bytes after it."""
        kind = 0
        tail = b""
        if self.children is not None:
            kind |= 1
            tail += b"".join(struct.pack(">q", c) for c in self.children)
            tail += OdbEncoder.var(1) * len(self.children)
        if self.compress is None:
            return kind, tail + self.body
        lzf = self.compress == "lzf"
        packed = OdbEncoder.lzf(self.body) if lzf else zlib.compress(self.body)
        growth = len(self.body) - len(packed) + self.misstate
        return kind | (2 if lzf else 6), tail + OdbEncoder.var(growth) + packed


class OdbChunk:
    """One MVStore chunk under construction; pages start at offset 256
    after the chunk header."""

    def __init__(self, chunk_id: int, block: int) -> None:
        self.chunk_id = chunk_id
        self.block = block
        self.body = bytearray(256)

    def page(self, map_id: int, count: int, body: bytes) -> int:
        """Add a leaf page that stores body, the keys and values, as it
        is, and return its page position."""
        return self.add(OdbPage(map_id, count, body))

    def add(self, page: OdbPage) -> int:
        """Add a page and return its page position."""
        kind, tail = page.kind_and_tail()
        head = OdbEncoder.var(page.map_id) + OdbEncoder.var(page.count)
        rest = head + bytes([kind]) + tail
        offset = len(self.body)
        length = 6 + len(rest)
        check = (
            _check_value(self.chunk_id) ^ _check_value(offset) ^ _check_value(length)
        )
        self.body += struct.pack(">iH", length, check) + rest
        return self.chunk_id << 38 | offset << 6 | kind & 1

    def meta(self, maps: dict[str, tuple[int, int]]) -> int:
        """Add the meta map page naming each map's (id, root position)
        and return its position."""
        entries: dict[str, str] = {}
        for name, (map_id, root) in maps.items():
            entries[f"name.{name}"] = f"{map_id:x}"
            entries[f"root.{map_id:x}"] = f"{root:x}"
        keys = sorted(entries)
        body = b"".join(OdbEncoder.text(k) for k in keys)
        body += b"".join(OdbEncoder.text(entries[k]) for k in keys)
        return self.page(0, len(keys), body)

    def encode(self, version: int | None, root: int, footer_version: int = -1) -> bytes:
        """The chunk with header and footer, a whole number of blocks;
        footer_version, when set, breaks the footer, and a version of
        None leaves the version out of both."""
        blocks = (len(self.body) + 128 + 4095) // 4096
        stamp = version if footer_version < 0 else footer_version
        head_version = "" if version is None else f",version:{version:x}"
        foot_version = "" if stamp is None else f",version:{stamp:x}"
        head = (
            f"chunk:{self.chunk_id:x},block:{self.block:x},len:{blocks:x},"
            f"root:{root:x}{head_version}\n"
        ).encode()
        data = bytearray(self.body)
        data[: len(head)] = head
        data += bytes(blocks * 4096 - len(data))
        foot = (
            f"chunk:{self.chunk_id:x},block:{self.block:x}{foot_version}\n"
        ).encode()
        data[-128 : -128 + len(foot)] = foot
        return bytes(data)


def odb_file(chunks: list[tuple[int, bytes]]) -> bytes:
    """An MVStore file of two file headers and the chunks, each placed
    at its (block, bytes)."""
    header = b"H:2,block:2,blockSize:1000,format:1\n"
    out = bytearray((header + bytes(4096 - len(header))) * 2)
    for block, data in chunks:
        at = block * 4096
        if len(out) < at:
            out += bytes(at - len(out))
        out[at : at + len(data)] = data
    return bytes(out)


def odb_graph(records: dict[int, bytes], strings: dict[str, int]) -> bytes:
    """An OverflowDB file in one chunk: the map stringToIntMappings with
    strings and the map nodes with the records, by node identifier."""
    chunk = OdbChunk(1, 2)
    names = sorted(strings)
    body = b"".join(OdbEncoder.string(s) for s in names)
    body += b"".join(OdbEncoder.integer(strings[s]) for s in names)
    string_root = chunk.page(3, len(names), body)
    ids = sorted(records)
    body = b"".join(OdbEncoder.long(i) for i in ids)
    body += b"".join(OdbEncoder.blob(records[i]) for i in ids)
    node_root = chunk.page(2, len(ids), body)
    root = chunk.meta(
        {"nodes": (2, node_root), "stringToIntMappings": (3, string_root)}
    )
    return odb_file([(2, chunk.encode(1, root))])


class Odb(OdbEncoder):
    """The encoders with the chunk, file and graph builders."""

    Chunk = OdbChunk
    Page = OdbPage
    file = staticmethod(odb_file)
    graph = staticmethod(odb_graph)


@pytest.fixture(scope="session")
def odb() -> type[Odb]:
    """The MVStore and OverflowDB encoders."""
    return Odb
