"""Tests of the MVStore reader of OverflowDB files and its value
decoders (cpg2py._formats._mvstore and _mvstore_values).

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
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._formats._decode import DecodeError
from cpg2py._formats._mvstore import MVStore
from cpg2py._formats._mvstore_values import Buffer, object_value, string_value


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
    with pytest.raises(DecodeError) as excinfo:
        object_value(Buffer(data))

    assert message in excinfo.value.args[0]


def _leaf(odb: Any, keys: range, value: str) -> bytes:
    body = b"".join(odb.long(k) for k in keys)
    return body + b"".join(odb.string(value) for _ in keys)


def test_mvstore_read_map_walks_inner_and_compressed_pages(odb: Any) -> None:
    chunk = odb.Chunk(1, 2)
    plain = chunk.page(5, 3, _leaf(odb, range(3), "plain"))
    lzf_body = _leaf(odb, range(3, 6), "a" * 15)
    lzf = chunk.add(odb.Page(5, 3, lzf_body, compress="lzf"))
    deflate_body = _leaf(odb, range(6, 8), "d" * 15)
    deflate = chunk.add(odb.Page(5, 2, deflate_body, compress="deflate"))
    keys = odb.long(3) + odb.long(6)
    inner = chunk.add(odb.Page(5, 2, keys, [plain, lzf, deflate]))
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

    with pytest.raises(DecodeError) as excinfo:
        store.read_map("absent", object_value, object_value)

    assert excinfo.value.args == ("no map absent",)


def _old_and_new_chunks(odb: Any) -> list[tuple[int, bytes]]:
    """Chunk 1 with the maps k and m, and the newer chunk 2, which
    keeps the page of k and replaces the page of m; each at its
    block."""
    old = odb.Chunk(1, 2)
    kept = old.page(4, 1, odb.long(1) + odb.string("kept"))
    replaced = old.page(5, 1, odb.long(1) + odb.string("old"))
    old_root = old.meta({"k": (4, kept), "m": (5, replaced)})
    new = odb.Chunk(2, 3)
    newer = new.page(5, 1, odb.long(1) + odb.string("new"))
    new_root = new.meta({"k": (4, kept), "m": (5, newer)})
    return [(2, old.encode(1, old_root)), (3, new.encode(2, new_root))]


def _incomplete_chunks(odb: Any) -> list[tuple[int, bytes]]:
    """Newer chunks that are not complete: one with a broken footer,
    one at another block than it states, and bytes that are no chunk."""
    broken = odb.Chunk(3, 4)
    misplaced = odb.Chunk(4, 9)
    return [
        (4, broken.encode(3, broken.meta({}), footer_version=9)),
        (5, misplaced.encode(4, misplaced.meta({}))),
        (6, b"chunk:1,block:zz\n" + bytes(4096 - 17)),
    ]


def test_mvstore_reads_newest_complete_chunk(odb: Any) -> None:
    data = odb.file([*_old_and_new_chunks(odb), *_incomplete_chunks(odb)])

    store = MVStore.parse(data)

    assert list(store.read_map("m", object_value, object_value)) == [(1, "new")]
    assert list(store.read_map("k", object_value, object_value)) == [(1, "kept")]


def _patched(
    odb: Any, change: Callable[[Any], int], patch: tuple[int, bytes] = (0, b"")
) -> bytes:
    """A file whose meta root is change(chunk), with the bytes of
    patch written at its offset of the page area."""
    at, raw = patch
    chunk = odb.Chunk(1, 2)
    root = change(chunk)
    data = bytearray(odb.file([(2, chunk.encode(1, root))]))
    start = 2 * 4096 + 256 + at
    data[start : start + len(raw)] = raw
    return bytes(data)


def _deflate_header_patched(odb: Any) -> bytes:
    """A file whose meta root is a Deflate page with two bytes of its
    Deflate header overwritten."""
    page = odb.Page(0, 0, b"a" * 100, compress="deflate")
    return _patched(odb, lambda c: int(c.add(page)), (10, b"xx"))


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
        (lambda odb: _patched(odb, _meta, (4, b"\x00\x00")), "check value"),
        (lambda odb: _patched(odb, lambda c: c.page(3, 0, b"")), "another map"),
        (lambda odb: _patched(odb, lambda c: _meta(c) | 1), "type differs"),
        (lambda odb: _patched(odb, lambda c: 9 << 38 | 256 << 6), "names no chunk"),
        (
            lambda odb: _patched(odb, _meta, (0, struct.pack(">i", 1 << 20))),
            "has length",
        ),
        (_deflate_header_patched, "header"),
    ],
)
def test_mvstore_broken_file_raises_decode_error(
    odb: Any, make: Callable[[Any], bytes], message: str
) -> None:
    with pytest.raises(DecodeError) as excinfo:
        MVStore.parse(make(odb))

    assert message in excinfo.value.args[0]


@pytest.mark.parametrize("own_first", [False, True])
def test_mvstore_inner_page_naming_itself_raises_decode_error(
    odb: Any, own_first: bool
) -> None:
    chunk = odb.Chunk(1, 2)
    leaf = chunk.page(2, 1, odb.long(1) + odb.string("v"))
    own = 1 << 38 | len(chunk.body) << 6 | 1
    children = [own, leaf] if own_first else [leaf, own]
    assert chunk.add(odb.Page(2, 1, odb.long(1), children)) == own
    store = MVStore.parse(odb.file([(2, chunk.encode(1, chunk.meta({"m": (2, own)})))]))

    with pytest.raises(DecodeError) as excinfo:
        # islice stops a walk without cycle check after 100 entries.
        list(itertools.islice(store.read_map("m", object_value, object_value), 100))

    assert "occurs twice" in excinfo.value.args[0]


@pytest.mark.parametrize("misstate", [-1, 1])
def test_mvstore_deflate_page_expanding_to_another_size_raises_decode_error(
    odb: Any, misstate: int
) -> None:
    chunk = odb.Chunk(1, 2)
    body = odb.long(1) + odb.blob(bytes(1000))
    page = chunk.add(odb.Page(2, 1, body, compress="deflate", misstate=misstate))
    store = MVStore.parse(
        odb.file([(2, chunk.encode(1, chunk.meta({"m": (2, page)})))])
    )

    with pytest.raises(DecodeError) as excinfo:
        list(store.read_map("m", object_value, object_value))

    assert "expands to" in excinfo.value.args[0]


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
