"""Fixtures of the graph file format tests."""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats import flatgraph
from cpg2py._formats.schema import JoernSchema


@pytest.fixture(scope="session")
def tiny_fg(data_dir: Path) -> Path:
    """Flatgraph file of tests/data/tiny-src by Joern 4.0.655."""
    return data_dir / "tiny-fg.bin"


@pytest.fixture(scope="session")
def tiny_exp(data_dir: Path) -> Path:
    """Exports of tiny-fg.bin by joern-export, one folder per format."""
    return data_dir / "tiny-exp"


@pytest.fixture(scope="session")
def schema() -> JoernSchema:
    return JoernSchema.bundled()


@pytest.fixture(scope="session")
def tiny_manifest(tiny_fg: Path) -> dict[str, Any]:
    """The JSON manifest at the end of tiny-fg.bin."""
    raw = tiny_fg.read_bytes()
    (offset,) = struct.unpack_from("<q", raw, 8)
    manifest: dict[str, Any] = json.loads(raw[offset:])
    return manifest


def _read(path: Path, schema: JoernSchema) -> Storage:
    return Storage(flatgraph.read(path, schema))


@pytest.fixture
def tiny(tiny_fg: Path, schema: JoernSchema) -> Storage:
    return _read(tiny_fg, schema)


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
        out = bytearray()
        for v in values:
            if v is None:
                out += b"\xc0"
            elif isinstance(v, bool):
                out += b"\xc3" if v else b"\xc2"
            elif isinstance(v, int):
                if 0 <= v < 128:
                    out.append(v)
                else:
                    out += b"\xd3" + struct.pack(">q", v)
            elif isinstance(v, float):
                out += b"\xcb" + struct.pack(">d", v)
            elif isinstance(v, str):
                raw = v.encode()
                out += b"\xd9" + bytes([len(raw)]) + raw
            elif isinstance(v, list):
                out += b"\xdc" + struct.pack(">H", len(v)) + OdbEncoder.pack(*v)
            else:
                out += bytes([0x80 | len(v)])
                for key, item in v.items():
                    out += OdbEncoder.pack(key, item)
        return bytes(out)

    @staticmethod
    def lzf(data: bytes) -> bytes:
        """An LZF stream of data, with back references of at least 3
        bytes found by a full search of the window."""
        out = bytearray()
        literal = bytearray()

        def flush() -> None:
            while literal:
                run = literal[:32]
                out.append(len(run) - 1)
                out.extend(run)
                del literal[:32]

        i = 0
        while i < len(data):
            best = distance = 0
            for j in range(max(0, i - 8192), i):
                n = 0
                while n < 264 and i + n < len(data) and data[j + n] == data[i + n]:
                    n += 1
                if n > best:
                    best, distance = n, i - j - 1
            if best < 3:
                literal.append(data[i])
                i += 1
                continue
            flush()
            n = best - 2
            if n < 7:
                out.append(n << 5 | distance >> 8)
            else:
                out += bytes([7 << 5 | distance >> 8, n - 7])
            out.append(distance & 0xFF)
            i += best
        flush()
        return bytes(out)


class OdbChunk:
    """One MVStore chunk under construction; pages start at offset 256
    after the chunk header."""

    def __init__(self, chunk_id: int, block: int) -> None:
        self.chunk_id = chunk_id
        self.block = block
        self.body = bytearray(256)

    def page(
        self,
        map_id: int,
        count: int,
        body: bytes,
        children: list[int] | None = None,
        compress: str | None = None,
        misstate: int = 0,
    ) -> int:
        """Add a page and return its page position. body holds the keys
        and values; children makes it an inner page; compress is "lzf"
        or "deflate", and misstate is added to the growth a Deflate page
        states."""
        kind = 0
        head = OdbEncoder.var(map_id) + OdbEncoder.var(count)
        tail = b""
        if children is not None:
            kind |= 1
            tail += b"".join(struct.pack(">q", c) for c in children)
            tail += OdbEncoder.var(1) * len(children)
        if compress == "lzf":
            kind |= 2
            packed = OdbEncoder.lzf(body)
            tail += OdbEncoder.var(len(body) - len(packed)) + packed
        elif compress == "deflate":
            kind |= 6
            packed = zlib.compress(body)
            tail += OdbEncoder.var(len(body) - len(packed) + misstate) + packed
        else:
            tail += body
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
    file = staticmethod(odb_file)
    graph = staticmethod(odb_graph)


@pytest.fixture(scope="session")
def odb() -> type[Odb]:
    """The MVStore and OverflowDB encoders."""
    return Odb
