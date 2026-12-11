"""Tests of the OverflowDB reader (cpg2py._formats.overflowdb).

test_overflowdb_read_joern_sample:
    The Joern 2.0.448 file of the tiny sample whose AST pass failed
    yields its five nodes with labels and properties, OVERLAYS as a
    list, and its REF and SOURCE_FILE edges.
test_overflowdb_read_graph_selects_reader:
    detect_format names the file OVERFLOWDB, and read_graph runs this
    reader for it.
test_overflowdb_read_values_and_edges:
    Each OverflowDB value type decodes to its Python value; a
    multi-valued property is a list, a property the schema lacks is a
    list only when it holds more than one value; edges come from the
    outgoing side in record order with edge keys for parallel edges,
    the edge property of REACHING_DEF becomes VARIABLE whatever its
    key, and that of an unknown edge type PROPERTY.
test_overflowdb_read_broken_file_raises_format_error:
    A file without the map nodes, a meta map entry that is not
    hexadecimal, a record that is no byte array, a record of another
    node, a record nested too deep, an unknown string index, an unknown
    value type, a property value that is no [value type id, value]
    pair or whose value does not fit its value type, a malformed
    property map, a non-integer count, an edge with two properties, an
    edge to no node, a truncated record and a single-valued property
    with two values raise FormatError naming the file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import GraphFormat, detect_format, overflowdb, read_graph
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
}


def _storage(path: Path, schema: JoernSchema) -> Storage:
    return Storage(overflowdb.read(path, schema))


def test_overflowdb_read_joern_sample(
    tiny_odb_partial: Path, schema: JoernSchema
) -> None:
    storage = _storage(tiny_odb_partial, schema)

    nodes = {n: storage.get_node_props(n) for n in storage.get_nodes()}
    edges = {e: storage.get_edge_props(e) for e in storage.get_edges()}

    assert nodes == {
        "1": {
            "label": "META_DATA",
            "LANGUAGE": "PHP",
            "ROOT": "/private/tmp/cpg2py-tiny/tiny-src",
            "VERSION": "0.1",
            "OVERLAYS": ["base", "controlflow", "typerel", "callgraph", "dataflowOss"],
        },
        "2": {
            "label": "NAMESPACE_BLOCK",
            "ORDER": 1,
            "FULL_NAME": "<global>",
            "FILENAME": "<unknown>",
            "NAME": "<global>",
        },
        "4": {"label": "FILE", "ORDER": 0, "NAME": "<unknown>"},
        "5": {"label": "NAMESPACE", "NAME": "<global>"},
        "6": {
            "label": "NAMESPACE_BLOCK",
            "FULL_NAME": "<speculatedMethods>",
            "NAME": "<speculatedMethods>",
        },
    }
    assert edges == {("2", "5", "REF", 0): {}, ("2", "4", "SOURCE_FILE", 0): {}}


def test_overflowdb_read_graph_selects_reader(
    tiny_odb_partial: Path, schema: JoernSchema
) -> None:
    assert detect_format(tiny_odb_partial) is GraphFormat.OVERFLOWDB
    storage = Storage(read_graph(tiny_odb_partial, GraphFormat.OVERFLOWDB, schema))
    assert len(list(storage.get_nodes())) == 5


def _write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "cpg.bin"
    path.write_bytes(data)
    return path


def test_overflowdb_read_values_and_edges(
    odb: Any, tmp_path: Path, schema: JoernSchema
) -> None:
    s = STRINGS
    first = odb.pack(
        10,
        s["CALL"],
        {
            s["NAME"]: [1, "f"],
            s["LINE_NUMBER"]: [4, 3],
            s["DYNAMIC_TYPE_HINT_FULL_NAME"]: [20, [[1, "a"]]],
            s["X_BOOL"]: [0, True],
            s["X_FLOAT"]: [7, 1.5],
            s["X_CHAR"]: [11, 65],
            s["X_BYTES"]: [12, [1, 2]],
            s["X_CHARS"]: [18, [104, 105]],
            s["X_REF"]: [9, 11],
            s["X_LIST"]: [8, [[5, 1], [5, 2]]],
            s["X_ONE"]: [8, [[1, "only"]]],
        },
        3,
        s["REACHING_DEF"],
        2,
        11,
        {s["VAR"]: [1, "$x"]},
        11,
        {s["VAR"]: [1, "$y"]},
        s["AST"],
        1,
        11,
        {},
        s["X_EDGE"],
        1,
        10,
        {s["VAR"]: [4, 7]},
        1,
        s["X_EDGE"],
        1,
        10,
        {s["VAR"]: [4, 7]},
    )
    second = odb.pack(
        11,
        s["CALL"],
        {s["NAME"]: [1, "g"], s["DYNAMIC_TYPE_HINT_FULL_NAME"]: [20, []]},
        0,
        2,
        s["REACHING_DEF"],
        2,
        10,
        {s["VAR"]: [1, "$x"]},
        10,
        {s["VAR"]: [1, "$y"]},
        s["AST"],
        1,
        10,
        {},
    )
    path = _write(tmp_path, odb.graph({10: first, 11: second}, STRINGS))

    storage = _storage(path, schema)

    assert storage.get_node_props("10") == {
        "label": "CALL",
        "NAME": "f",
        "LINE_NUMBER": 3,
        "DYNAMIC_TYPE_HINT_FULL_NAME": ["a"],
        "X_BOOL": True,
        "X_FLOAT": 1.5,
        "X_CHAR": "A",
        "X_BYTES": [1, 2],
        "X_CHARS": ["h", "i"],
        "X_REF": "11",
        "X_LIST": [1, 2],
        "X_ONE": "only",
    }
    assert storage.get_node_props("11") == {
        "label": "CALL",
        "NAME": "g",
        "DYNAMIC_TYPE_HINT_FULL_NAME": [],
    }
    assert {e: storage.get_edge_props(e) for e in storage.get_edges()} == {
        ("10", "11", "REACHING_DEF", 0): {"VARIABLE": "$x"},
        ("10", "11", "REACHING_DEF", 1): {"VARIABLE": "$y"},
        ("10", "11", "AST", 0): {},
        ("10", "10", "X_EDGE", 0): {"PROPERTY": 7},
    }


def _without_nodes(odb: Any) -> bytes:
    chunk = odb.Chunk(1, 2)
    return bytes(odb.file([(2, chunk.encode(1, chunk.meta({})))]))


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
        (_graph(1, 1), "ends inside"),
        (_graph(1, 1, {2: [8, [[1, "a"], [1, "b"]]]}, 0, 0), "holds 2 values"),
    ],
)
def test_overflowdb_read_broken_file_raises_format_error(
    odb: Any, tmp_path: Path, schema: JoernSchema, make: Any, message: str
) -> None:
    path = _write(tmp_path, make(odb))

    with pytest.raises(FormatError, match=message) as caught:
        overflowdb.read(path, schema)

    assert caught.value.path == str(path)
