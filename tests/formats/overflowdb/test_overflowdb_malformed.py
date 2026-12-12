"""Tests of the OverflowDB reader on malformed records and files
(cpg2py._formats.overflowdb).

test_overflowdb_read_broken_file_raises_format_error:
    A file without the map nodes or the map stringToIntMappings, a
    meta map entry that is not
    hexadecimal, a record that is no byte array, a record of another
    node, a record nested too deep, an unknown string index, an unknown
    value type, a property value that is no [value type id, value]
    pair or whose value does not fit its value type, a malformed
    property map, a non-integer count, an edge with two properties, an
    edge to no node, an incoming edge from no node or naming an edge
    its source lacks, a truncated record and a single-valued property
    with two values raise FormatError naming the file.
test_overflowdb_read_codec_error_is_cause_of_format_error:
    The FormatError of a record a codec rejects carries the message of
    the codec's DecodeError and that error as its cause.
test_overflowdb_read_negative_count_or_trailing_value_raises_format_error:
    Disabled reproduction: a record with a negative count of outgoing
    edge types, of edges or of incoming edge types, or with a value
    after its incoming edges, raises FormatError naming the file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py._exceptions import FormatError
from cpg2py._formats import overflowdb
from cpg2py._formats._decode import DecodeError
from cpg2py._formats.schema import JoernSchema

STRINGS = {
    "CALL": 1,
    "NAME": 2,
    "LINE_NUMBER": 3,
    "DYNAMIC_TYPE_HINT_FULL_NAME": 4,
    "X_BOOL": 5,
    "X_FLOAT": 6,
    "X_CHAR": 7,
    "X_BYTES": 8,
    "X_CHARS": 9,
    "X_REF": 10,
    "X_LIST": 11,
    "X_ONE": 12,
    "REACHING_DEF": 13,
    "AST": 14,
    "X_EDGE": 15,
    "VAR": 16,
    "CFG": 17,
}


def _without_nodes(odb: Any) -> bytes:
    chunk = odb.Chunk(1, 2)
    return bytes(odb.file([(2, chunk.encode(1, chunk.meta({})))]))


def _without_strings(odb: Any) -> bytes:
    chunk = odb.Chunk(1, 2)
    return bytes(odb.file([(2, chunk.encode(1, chunk.meta({"nodes": (2, 0)})))]))


def _string_record(odb: Any) -> bytes:
    chunk = odb.Chunk(1, 2)
    nodes = chunk.page(2, 1, odb.long(1) + odb.string("x"))
    strings = chunk.page(3, 0, b"")
    root = chunk.meta({"nodes": (2, nodes), "stringToIntMappings": (3, strings)})
    return bytes(odb.file([(2, chunk.encode(1, root))]))


def _graph(*values: Any) -> Any:
    return lambda odb: odb.graph({1: odb.pack(*values)}, STRINGS)


def _meta_text(name_value: str, root_value: str) -> Any:
    """A file whose meta map gives name_value as the id of the map
    nodes and root_value as the root of map 2."""

    def make(odb: Any) -> bytes:
        chunk = odb.Chunk(1, 2)
        keys = ["name.nodes", "root.2"]
        body = b"".join(odb.text(k) for k in keys)
        body += odb.text(name_value) + odb.text(root_value)
        root = chunk.page(0, 2, body)
        return bytes(odb.file([(2, chunk.encode(1, root))]))

    return make


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (_without_nodes, "no map nodes"),
        (_without_strings, "no map stringToIntMappings"),
        (_string_record, "not a byte array"),
        (_graph(2, 1, {}, 0, 0), "names node 2"),
        (_graph(1, 99, {}, 0, 0), "no string with index 99"),
        (_graph(1, 1, {2: [10, None]}, 0, 0), "value type 10"),
        (_graph(1, 1, {2: 5}, 0, 0), "not a \\[value type id, value\\] pair"),
        (_graph(1, 1, {2: [[1], "x"]}, 0, 0), "value type \\[1\\]"),
        (_graph(1, 1, {2: [5, "x"]}, 0, 0), "does not fit value type 5"),
        (_graph(1, 1, {2: [7, 1]}, 0, 0), "does not fit value type 7"),
        (_graph(1, 1, {2: [0, 1]}, 0, 0), "does not fit value type 0"),
        (_graph(1, 1, {2: [1, 1]}, 0, 0), "does not fit value type 1"),
        (_graph(1, 1, {2: [9, "x"]}, 0, 0), "does not fit value type 9"),
        (_graph(1, 1, {2: [8, 5]}, 0, 0), "does not fit value type 8"),
        (_graph(1, 1, {2: [20, 5]}, 0, 0), "does not fit value type 20"),
        (_graph(1, 1, {2: [18, "x"]}, 0, 0), "does not fit value type 18"),
        (_graph(1, 1, {2: [18, ["x"]]}, 0, 0), "does not fit value type 11"),
        (_graph(1, 1, {2: [11, -1]}, 0, 0), "does not fit value type 11"),
        (_graph(1, 1, {2: [11, 0x10000]}, 0, 0), "does not fit value type 11"),
        (_graph(1, 1, {2: [12, None]}, 0, 0), "does not fit value type 12"),
        (_graph(1, 1, {2: [12, [True]]}, 0, 0), "does not fit value type 2"),
        (_graph(1, 1, {2: [19, [1]]}, 0, 0), "does not fit value type 0"),
        (lambda odb: odb.graph({1: b"\x91" * 5000 + b"\x01"}, STRINGS), "nest"),
        (_meta_text("zz", "0"), "'zz' is not hexadecimal"),
        (_meta_text("2", "zz"), "'zz' is not hexadecimal"),
        (_graph(1, 1, [1], 0, 0), "not a property map"),
        (_graph(1, 1, {}, "x"), "not an integer"),
        (_graph(1, 1, {}, 1, 13, 1, 1, {1: [1, "a"], 2: [1, "b"]}, 0), "edge with"),
        (_graph(1, 1, {}, 1, 14, 1, 7, {}, 0), "no node"),
        (_graph(1, 1, {}, 0, 1, 14, 1, 7, {}), "incoming AST edge 7 -> 1: no node"),
        (_graph(1, 1, {}, 0, 1, 14, 1, 1, {}), "names more edges"),
        (_graph(1, 1, {}, 0, 1, 14, 1, 1, [1]), "not a property map"),
        (_graph(1, 1), "ends inside"),
        (_graph(1, 1, {2: [8, [[1, "a"], [1, "b"]]]}, 0, 0), "holds 2 values"),
    ],
)
def test_overflowdb_read_broken_file_raises_format_error(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    write_cpg_bin: Callable[[Path, bytes], Path],
    make: Any,
    message: str,
) -> None:
    path = write_cpg_bin(tmp_path, make(odb))

    with pytest.raises(FormatError, match=message) as caught:
        overflowdb.read(path, schema)

    assert caught.value.path == str(path)


def test_overflowdb_read_codec_error_is_cause_of_format_error(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    write_cpg_bin: Callable[[Path, bytes], Path],
) -> None:
    path = write_cpg_bin(tmp_path, _graph(1, 1)(odb))

    with pytest.raises(FormatError) as caught:
        overflowdb.read(path, schema)

    assert caught.value.message.startswith("MessagePack data ends inside a value")
    assert isinstance(caught.value.__cause__, DecodeError)


@pytest.mark.xfail(
    strict=True,
    reason="the OverflowDB reader reads a negative count as 0 and ignores "
    "the values after the incoming edges of a record",
)
@pytest.mark.parametrize(
    "make",
    [
        _graph(1, 1, {}, -1, 0),  # count of outgoing edge types
        _graph(1, 1, {}, 1, 14, -1, 0),  # count of AST edges
        _graph(1, 1, {}, 0, -1),  # count of incoming edge types
        _graph(1, 1, {}, 0, 0, 7),  # a value after the incoming edges
    ],
)
def test_overflowdb_read_negative_count_or_trailing_value_raises_format_error(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    write_cpg_bin: Callable[[Path, bytes], Path],
    make: Any,
) -> None:
    path = write_cpg_bin(tmp_path, make(odb))

    with pytest.raises(FormatError) as caught:
        overflowdb.read(path, schema)

    assert caught.value.path == str(path)
