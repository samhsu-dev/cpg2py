"""Tests of the codecs of OverflowDB files (cpg2py._formats._lzf,
_msgpack, _mvstore and _mvstore_values).

test_lzf_expand_literal_and_back_reference:
    A literal run copies bytes; a back reference copies earlier
    output, also when it overlaps the bytes it produces and when its
    length takes the extra length byte.
test_lzf_expand_broken_stream_raises_decode_error:
    A stream that ends inside a run, refers before the start of the
    output or expands to another size is rejected.
test_msgpack_value_decodes_each_type:
    Every MessagePack type that OverflowDB records may hold decodes to
    its Python value, also arrays nested MAX_DEPTH deep, and the value
    after it is read next.
test_msgpack_value_reads_values_in_sequence:
    Successive calls read successive values up to the end of the data.
test_msgpack_value_broken_data_raises_decode_error:
    Truncated data, an extension type, a non-UTF-8 string, a container
    map key and arrays or maps nested deeper than MAX_DEPTH are
    rejected.
test_mvstore_object_value_decodes_each_tag:
    Every object data type tag OverflowDB maps use decodes to its
    value, strings with one- to three-byte code units, and the value
    after it is read next.
test_mvstore_object_value_broken_data_raises_decode_error:
    An unused tag, an array of another class and truncated data are
    rejected.
test_mvstore_read_map_walks_inner_and_compressed_pages:
    A map whose root is an inner page yields the entries of its plain,
    LZF and Deflate leaf pages in key order; an empty map yields
    nothing.
test_mvstore_read_map_absent_map_raises_decode_error:
    A map the meta map does not name is rejected when read_map is
    called, before any entry is read.
test_mvstore_reads_newest_complete_chunk:
    The meta map comes from the complete chunk with the highest
    version; a chunk with another footer, a misplaced header or an
    unreadable header is skipped, and pages of older chunks stay
    readable.
test_mvstore_broken_file_raises_decode_error:
    No file header, no complete chunk (also when every chunk lacks its
    version), a page failing its check value, a page of another map, a
    page whose type differs from its position, a position naming no
    chunk, a page length past the file and a broken Deflate stream are
    rejected.
test_mvstore_inner_page_naming_itself_raises_decode_error:
    An inner page that names its own position as a child, first or
    last, is rejected instead of walked again.
test_mvstore_deflate_page_expanding_to_another_size_raises_decode_error:
    A Deflate page whose stream expands to more or fewer bytes than its
    stated growth gives is rejected.
test_mvstore_reads_joern_sample:
    The maps metadata and nodes of the Joern 2.0.448 sample give their
    entries, and stringToIntMappings maps each string to its index.
"""

from __future__ import annotations

import itertools
import struct
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py._formats import _lzf
from cpg2py._formats._decode import DecodeError
from cpg2py._formats._msgpack import MAX_DEPTH, Unpacker
from cpg2py._formats._mvstore import MVStore
from cpg2py._formats._mvstore_values import Buffer, object_value, string_value


def _nested(depth: int) -> Any:
    """1 inside depth one-element lists."""
    value: Any = 1
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize(
    ("stream", "expected"),
    [
        (b"", b""),
        (b"\x02abc", b"abc"),
        # literal "ab", then length 2 + 2 at distance 2
        (b"\x01ab\x40\x01", b"ababab"),
        # literal "a", then length 7 + 3 + 2 at distance 1, overlapping
        (b"\x00a\xe0\x03\x00", b"a" * 13),
    ],
)
def test_lzf_expand_literal_and_back_reference(stream: bytes, expected: bytes) -> None:
    assert _lzf.expand(stream, len(expected)) == expected


@pytest.mark.parametrize(
    ("stream", "size", "message"),
    [
        (b"\x05ab", 6, "literal run"),
        (b"\x00a\x40", 4, "past the end"),
        (b"\x00a\x40\x05", 5, "before the start"),
        (b"\x02abc", 4, "3 bytes instead of 4"),
    ],
)
def test_lzf_expand_broken_stream_raises_decode_error(
    stream: bytes, size: int, message: str
) -> None:
    with pytest.raises(DecodeError, match=message):
        _lzf.expand(stream, size)


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"\x05", 5),
        (b"\xff", -1),
        (b"\xc0", None),
        (b"\xc2", False),
        (b"\xc3", True),
        (b"\xcc\xc8", 200),
        (b"\xcd\x01\x00", 256),
        (b"\xce\x00\x01\x00\x00", 65536),
        (b"\xcf" + struct.pack(">Q", 1 << 40), 1 << 40),
        (b"\xd0\x80", -128),
        (b"\xd1\x80\x00", -32768),
        (b"\xd2\x80\x00\x00\x00", -(1 << 31)),
        (b"\xd3" + struct.pack(">q", -(1 << 40)), -(1 << 40)),
        (b"\xca" + struct.pack(">f", 1.5), 1.5),
        (b"\xcb" + struct.pack(">d", 2.25), 2.25),
        (b"\xa3abc", "abc"),
        (b"\xd9\x02\xc3\xa9", "é"),
        (b"\xda\x00\x01x", "x"),
        (b"\xdb\x00\x00\x00\x01y", "y"),
        (b"\xc4\x02\x00\x01", b"\x00\x01"),
        (b"\xc5\x00\x01\x02", b"\x02"),
        (b"\xc6\x00\x00\x00\x00", b""),
        (b"\x92\x01\xa1a", [1, "a"]),
        (b"\xdc\x00\x01\x90", [[]]),
        (b"\xdd\x00\x00\x00\x00", []),
        (b"\x81\x01\xa1b", {1: "b"}),
        (b"\xde\x00\x01\xa1k\xc0", {"k": None}),
        (b"\xdf\x00\x00\x00\x00", {}),
        (b"\x91" * MAX_DEPTH + b"\x01", _nested(MAX_DEPTH)),
    ],
)
def test_msgpack_value_decodes_each_type(data: bytes, expected: Any) -> None:
    unpacker = Unpacker(data + b"\x01")

    value = unpacker.value()

    assert value == expected
    assert type(value) is type(expected)
    assert unpacker.value() == 1


def test_msgpack_value_reads_values_in_sequence() -> None:
    unpacker = Unpacker(b"\x01\xa1x\x90")

    assert [unpacker.value(), unpacker.value(), unpacker.value()] == [1, "x", []]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "ends inside"),
        (b"\xa3ab", "ends inside"),
        (b"\xcd\x01", "ends inside"),
        (b"\xd4\x01\x00", "type 0xd4"),
        (b"\xc1", "type 0xc1"),
        (b"\xa1\xff", "string"),
        (b"\x81\x90\x01", "key is a list"),
        (b"\x91" * (MAX_DEPTH + 1) + b"\x01", "nest deeper"),
        (b"\x81\x01" * (MAX_DEPTH + 1) + b"\x01", "nest deeper"),
        (b"\x91" * 5000 + b"\x01", "nest deeper"),
    ],
)
def test_msgpack_value_broken_data_raises_decode_error(
    data: bytes, message: str
) -> None:
    with pytest.raises(DecodeError, match=message):
        Unpacker(data).value()


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"\x40", 0),
        (b"\x4f", 15),
        (b"\x50", 0),
        (b"\x57", 7),
        (b"\x04\x90\x01", 144),
        (b"\x05\x2a", 42),
        (b"\x21\x05", -5),
        (b"\x23\x05", -5),
        (b"\x22" + struct.pack(">i", -7), -7),
        (b"\x24" + struct.pack(">q", 1 << 40), 1 << 40),
        (b"\x5bxyz", "xyz"),
        (b"\x0b\x02ab", "ab"),
        (b"\x5a\xc3\xa9\xe2\x82\xac", "é€"),
        (b"\x6a\x01\x02", b"\x01\x02"),
        (b"\x0e\x01\x02\x01\x02", b"\x01\x02"),
        (b"\x00", None),
        (b"\x01", False),
        (b"\x20", True),
    ],
)
def test_mvstore_object_value_decodes_each_tag(data: bytes, expected: Any) -> None:
    buf = Buffer(data + b"\x20")

    value = object_value(buf)

    assert value == expected
    assert type(value) is type(expected)
    assert object_value(buf) is True


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"\x07", "type tag 7"),
        (b"\x0e\x02", "class id 2"),
        (b"\x5bx", "ends inside"),
        (b"\x04\x80", "ends inside"),
    ],
)
def test_mvstore_object_value_broken_data_raises_decode_error(
    data: bytes, message: str
) -> None:
    with pytest.raises(DecodeError, match=message):
        object_value(Buffer(data))


def _leaf(odb: Any, keys: range, value: str) -> bytes:
    body = b"".join(odb.long(k) for k in keys)
    return body + b"".join(odb.string(value) for _ in keys)


def test_mvstore_read_map_walks_inner_and_compressed_pages(odb: Any) -> None:
    chunk = odb.Chunk(1, 2)
    plain = chunk.page(5, 3, _leaf(odb, range(3), "plain"))
    lzf = chunk.page(5, 3, _leaf(odb, range(3, 6), "a" * 15), compress="lzf")
    deflate = chunk.page(5, 2, _leaf(odb, range(6, 8), "d" * 15), compress="deflate")
    inner = chunk.page(5, 2, odb.long(3) + odb.long(6), [plain, lzf, deflate])
    empty = chunk.page(6, 0, b"")
    root = chunk.meta({"m": (5, inner), "e": (6, empty), "z": (7, 0)})
    store = MVStore.parse(odb.file([(2, chunk.encode(1, root))]))

    found = list(store.read_map("m", object_value, object_value))

    assert [k for k, _ in found] == list(range(8))
    assert [v for _, v in found] == ["plain"] * 3 + ["a" * 15] * 3 + ["d" * 15] * 2
    assert list(store.read_map("e", object_value, object_value)) == []
    assert list(store.read_map("z", object_value, object_value)) == []


def test_mvstore_read_map_absent_map_raises_decode_error(odb: Any) -> None:
    chunk = odb.Chunk(1, 2)
    store = MVStore.parse(odb.file([(2, chunk.encode(1, chunk.meta({"z": (7, 0)})))]))

    with pytest.raises(DecodeError, match="no map absent"):
        store.read_map("absent", object_value, object_value)


def test_mvstore_reads_newest_complete_chunk(odb: Any) -> None:
    old = odb.Chunk(1, 2)
    kept = old.page(4, 1, odb.long(1) + odb.string("kept"))
    replaced = old.page(5, 1, odb.long(1) + odb.string("old"))
    old_root = old.meta({"k": (4, kept), "m": (5, replaced)})
    new = odb.Chunk(2, 3)
    newer = new.page(5, 1, odb.long(1) + odb.string("new"))
    new_root = new.meta({"k": (4, kept), "m": (5, newer)})
    broken = odb.Chunk(3, 4)
    broken_root = broken.meta({})
    misplaced = odb.Chunk(4, 9)
    misplaced_root = misplaced.meta({})
    garbage = b"chunk:1,block:zz\n" + bytes(4096 - 17)
    data = odb.file(
        [
            (2, old.encode(1, old_root)),
            (3, new.encode(2, new_root)),
            (4, broken.encode(3, broken_root, footer_version=9)),
            (5, misplaced.encode(4, misplaced_root)),
            (6, garbage),
        ]
    )

    store = MVStore.parse(data)

    assert list(store.read_map("m", object_value, object_value)) == [(1, "new")]
    assert list(store.read_map("k", object_value, object_value)) == [(1, "kept")]


def _patched(odb: Any, change: Callable[[Any], int], at: int, raw: bytes) -> bytes:
    """A file whose meta root is change(chunk), with raw written at
    offset at of the page area."""
    chunk = odb.Chunk(1, 2)
    root = change(chunk)
    data = bytearray(odb.file([(2, chunk.encode(1, root))]))
    start = 2 * 4096 + 256 + at
    data[start : start + len(raw)] = raw
    return bytes(data)


def _meta(chunk: Any) -> int:
    return int(chunk.meta({}))


def _without_version(odb: Any) -> bytes:
    """Two chunks whose header and footer both lack the version."""
    chunks = []
    for chunk_id, block in ((1, 2), (2, 3)):
        chunk = odb.Chunk(chunk_id, block)
        chunks.append((block, chunk.encode(None, chunk.meta({}))))
    return bytes(odb.file(chunks))


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (lambda odb: b"XYZ", "no MVStore file header"),
        (lambda odb: odb.file([]), "no complete chunk"),
        (_without_version, "no complete chunk"),
        (lambda odb: _patched(odb, _meta, 4, b"\x00\x00"), "check value"),
        (
            lambda odb: _patched(odb, lambda c: c.page(3, 0, b""), 0, b""),
            "another map",
        ),
        (
            lambda odb: _patched(odb, lambda c: _meta(c) | 1, 0, b""),
            "type differs",
        ),
        (
            lambda odb: _patched(odb, lambda c: 9 << 38 | 256 << 6, 0, b""),
            "names no chunk",
        ),
        (
            lambda odb: _patched(odb, _meta, 0, struct.pack(">i", 1 << 20)),
            "has length",
        ),
        (
            lambda odb: _patched(
                odb, lambda c: c.page(0, 0, b"a" * 100, compress="deflate"), 10, b"xx"
            ),
            "header",
        ),
    ],
)
def test_mvstore_broken_file_raises_decode_error(
    odb: Any, make: Callable[[Any], bytes], message: str
) -> None:
    with pytest.raises(DecodeError, match=message):
        MVStore.parse(make(odb))


@pytest.mark.parametrize("own_first", [False, True])
def test_mvstore_inner_page_naming_itself_raises_decode_error(
    odb: Any, own_first: bool
) -> None:
    chunk = odb.Chunk(1, 2)
    leaf = chunk.page(2, 1, odb.long(1) + odb.string("v"))
    own = 1 << 38 | len(chunk.body) << 6 | 1
    children = [own, leaf] if own_first else [leaf, own]
    assert chunk.page(2, 1, odb.long(1), children) == own
    store = MVStore.parse(odb.file([(2, chunk.encode(1, chunk.meta({"m": (2, own)})))]))

    with pytest.raises(DecodeError, match="occurs twice"):
        # islice stops a walk without cycle check after 100 entries.
        list(itertools.islice(store.read_map("m", object_value, object_value), 100))


@pytest.mark.parametrize("misstate", [-1, 1])
def test_mvstore_deflate_page_expanding_to_another_size_raises_decode_error(
    odb: Any, misstate: int
) -> None:
    chunk = odb.Chunk(1, 2)
    body = odb.long(1) + odb.blob(bytes(1000))
    page = chunk.page(2, 1, body, compress="deflate", misstate=misstate)
    store = MVStore.parse(
        odb.file([(2, chunk.encode(1, chunk.meta({"m": (2, page)})))])
    )

    with pytest.raises(DecodeError, match="expands to"):
        list(store.read_map("m", object_value, object_value))


def test_mvstore_reads_joern_sample(tiny_odb_partial: Path) -> None:
    store = MVStore.parse(tiny_odb_partial.read_bytes())

    metadata = dict(store.read_map("metadata", object_value, object_value))
    nodes = list(store.read_map("nodes", object_value, object_value))
    strings = dict(store.read_map("stringToIntMappings", object_value, object_value))

    assert len(metadata) == 4
    assert metadata["LIBRARY_VERSIONS_MAX_ID"] == "1"
    assert len(nodes) == 5
    assert strings["META_DATA"] == 1
    assert strings["NAMESPACE_BLOCK"] == 5
    assert sorted(strings.values()) == list(range(1, 15))
    assert string_value(Buffer(b"\x02hi")) == "hi"
