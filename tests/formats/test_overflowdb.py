"""Tests of the OverflowDB reader (cpg2py._formats.overflowdb).

test_overflowdb_read_joern_sample:
    The Joern 2.0.448 file of the tiny sample whose AST pass failed
    yields its five nodes with labels and properties, OVERLAYS as a
    list, the schema default for each single-valued, required
    property a record lacks, and its REF and SOURCE_FILE edges.
test_overflowdb_read_full_joern_sample:
    The Joern 2.0.448 file of the whole tiny sample yields the node
    labels, the edge counts per edge type and the NAME and CODE values
    of the Joern 4.0.655 flatgraph file of the same source, except for
    the named differences between the two Joern versions.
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
test_overflowdb_read_incoming_order:
    The incoming edges of a node follow the incoming edges of its
    record, edge label after edge label, and parallel edges take
    their places in edge key order.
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

from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import (
    GraphFormat,
    detect_format,
    flatgraph,
    overflowdb,
    read_graph,
)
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

# The single-valued, required CALL properties and their schema
# defaults, which a CALL record lacking them reads as.
CALL_DEFAULTS = {
    "ARGUMENT_INDEX": -1,
    "CODE": "<empty>",
    "DISPATCH_TYPE": "<empty>",
    "METHOD_FULL_NAME": "<empty>",
    "NAME": "<empty>",
    "ORDER": -1,
    "SIGNATURE": "",
    "TYPE_FULL_NAME": "<empty>",
}


def _storage(path: Path, schema: JoernSchema) -> Storage:
    return Storage(overflowdb.read(path, schema))


def test_overflowdb_read_joern_sample(
    tiny_odb_partial: Path, schema: JoernSchema
) -> None:
    storage = _storage(tiny_odb_partial, schema)

    nodes = {n: storage.node_properties(n) for n in storage.nodes()}
    edges = {e: storage.edge_properties(e) for e in storage.edges()}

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
            "CODE": "<empty>",
        },
        "4": {
            "label": "FILE",
            "ORDER": 0,
            "NAME": "<unknown>",
            "CODE": "<empty>",
            "CONTENT": "<empty>",
        },
        "5": {"label": "NAMESPACE", "NAME": "<global>", "ORDER": -1, "CODE": "<empty>"},
        "6": {
            "label": "NAMESPACE_BLOCK",
            "FULL_NAME": "<speculatedMethods>",
            "NAME": "<speculatedMethods>",
            "ORDER": -1,
            "FILENAME": "<empty>",
            "CODE": "<empty>",
        },
    }
    assert edges == {("2", "5", "REF", 0): {}, ("2", "4", "SOURCE_FILE", 0): {}}


def _labels(storage: Storage) -> Counter[Any]:
    return Counter(storage.node_property(n, "label") for n in storage.nodes())


def _edge_types(storage: Storage) -> Counter[str]:
    return Counter(etype for _, _, etype, _ in storage.edges())


def _values(storage: Storage, key: str) -> Counter[Any]:
    return Counter(
        (storage.node_property(n, "label"), storage.node_property(n, key))
        for n in storage.nodes()
    )


def test_overflowdb_read_full_joern_sample(
    data_dir: Path, tiny_fg: Path, schema: JoernSchema
) -> None:
    odb = _storage(data_dir / "tiny-odb.bin", schema)
    fg = Storage(flatgraph.read(tiny_fg, schema))

    # Joern 4 adds BINDING nodes with BINDS and REF edges, a TYPE and a
    # TYPE_DECL "add" for the method add, a MODIFIER under each of the
    # methods add, greet and run, and a REF edge from the identifier
    # $this of the field initializer `$count = 0`, which both versions
    # place in the constructor, to the parameter this.
    assert _labels(fg) - _labels(odb) == {
        "BINDING": 2,
        "MODIFIER": 3,
        "TYPE": 1,
        "TYPE_DECL": 1,
    }
    assert not _labels(odb) - _labels(fg)
    assert _edge_types(fg) - _edge_types(odb) == {
        "AST": 4,
        "BINDS": 2,
        "CONTAINS": 1,
        "REF": 4,
        "SOURCE_FILE": 1,
    }
    assert not _edge_types(odb) - _edge_types(fg)
    # Joern 2 names the temporary of `new Counter()` tmp0, Joern 4
    # run@tmp-0; the stub of the unresolved call $counter->add has
    # parameters p0 to p2 in Joern 2 and p0, p1 in Joern 4, and that of
    # <operator>.alloc none in Joern 2 and p0 in Joern 4.
    assert _values(odb, "NAME") - _values(fg, "NAME") == {
        ("IDENTIFIER", "tmp0"): 3,
        ("LOCAL", "tmp0"): 1,
        ("METHOD_PARAMETER_IN", "p2"): 1,
        ("METHOD_PARAMETER_OUT", "p2"): 1,
    }
    assert _values(fg, "NAME") - _values(odb, "NAME") == {
        ("BINDING", "__invoke"): 1,
        ("BINDING", "add"): 1,
        ("IDENTIFIER", "run@tmp-0"): 3,
        ("LOCAL", "run@tmp-0"): 1,
        ("METHOD_PARAMETER_IN", "p0"): 1,
        ("METHOD_PARAMETER_OUT", "p0"): 1,
        ("MODIFIER", None): 3,
        ("TYPE", "add"): 1,
        ("TYPE_DECL", "add"): 1,
    }
    # Joern 2 also stores the CODE "" for the block of `new Counter()`,
    # writes the constructor call and method as Counter->__construct,
    # and lists this among the parameters in the CODE of the method add.
    assert _values(odb, "CODE") - _values(fg, "CODE") == {
        ("BLOCK", ""): 1,
        ("CALL", "$tmp0 = Counter.<alloc>()"): 1,
        ("CALL", "Counter->__construct()"): 1,
        ("IDENTIFIER", "$tmp0"): 3,
        ("LOCAL", "$tmp0"): 1,
        ("METHOD", "Counter->__construct"): 1,
        ("METHOD", "PUBLIC function add(this,$step)"): 1,
        ("METHOD_PARAMETER_IN", "p2"): 1,
        ("METHOD_PARAMETER_OUT", "p2"): 1,
    }
    assert _values(fg, "CODE") - _values(odb, "CODE") == {
        ("BINDING", None): 2,
        ("BLOCK", "<empty>"): 1,
        ("CALL", "$run@tmp-0 = Counter.<alloc>()"): 1,
        ("CALL", "new Counter()"): 1,
        ("IDENTIFIER", "$run@tmp-0"): 3,
        ("LOCAL", "$run@tmp-0"): 1,
        ("METHOD", "PUBLIC CONSTRUCTOR function __construct()"): 1,
        ("METHOD", "PUBLIC function add($step)"): 1,
        ("METHOD_PARAMETER_IN", "p0"): 1,
        ("METHOD_PARAMETER_OUT", "p0"): 1,
        ("MODIFIER", "<empty>"): 3,
        ("TYPE", None): 1,
        ("TYPE_DECL", "add"): 1,
    }


def test_overflowdb_read_graph_selects_reader(
    tiny_odb_partial: Path, schema: JoernSchema
) -> None:
    assert detect_format(tiny_odb_partial) is GraphFormat.OVERFLOWDB
    storage = Storage(read_graph(tiny_odb_partial, GraphFormat.OVERFLOWDB, schema))
    assert len(list(storage.nodes())) == 5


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

    assert storage.node_properties("10") == {
        **CALL_DEFAULTS,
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
    assert storage.node_properties("11") == {
        **CALL_DEFAULTS,
        "label": "CALL",
        "NAME": "g",
        "DYNAMIC_TYPE_HINT_FULL_NAME": [],
    }
    assert {e: storage.edge_properties(e) for e in storage.edges()} == {
        ("10", "11", "REACHING_DEF", 0): {"VARIABLE": "$x"},
        ("10", "11", "REACHING_DEF", 1): {"VARIABLE": "$y"},
        ("10", "11", "AST", 0): {},
        ("10", "10", "X_EDGE", 0): {"PROPERTY": 7},
    }


def test_overflowdb_read_incoming_order(
    odb: Any, tmp_path: Path, schema: JoernSchema
) -> None:
    s = STRINGS
    records = {
        1: odb.pack(
            1, s["CALL"], {}, 2, s["AST"], 1, 3, {}, s["CFG"], 2, 3, {}, 3, {}, 0
        ),
        2: odb.pack(2, s["CALL"], {}, 1, s["CFG"], 1, 3, {}, 0),
        # Incoming CFG edges from 2, then the two from 1, then AST.
        3: odb.pack(
            3, s["CALL"], {}, 0, 2, s["CFG"], 3, 2, {}, 1, {}, 1, {}, s["AST"], 1, 1, {}
        ),
    }
    path = _write(tmp_path, odb.graph(records, STRINGS))

    storage = _storage(path, schema)

    assert list(storage.in_edges("3")) == [
        ("2", "3", "CFG", 0),
        ("1", "3", "CFG", 0),
        ("1", "3", "CFG", 1),
        ("1", "3", "AST", 0),
    ]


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
    odb: Any, tmp_path: Path, schema: JoernSchema, make: Any, message: str
) -> None:
    path = _write(tmp_path, make(odb))

    with pytest.raises(FormatError, match=message) as caught:
        overflowdb.read(path, schema)

    assert caught.value.path == str(path)


def test_overflowdb_read_codec_error_is_cause_of_format_error(
    odb: Any, tmp_path: Path, schema: JoernSchema
) -> None:
    path = _write(tmp_path, _graph(1, 1)(odb))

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
    odb: Any, tmp_path: Path, schema: JoernSchema, make: Any
) -> None:
    path = _write(tmp_path, make(odb))

    with pytest.raises(FormatError) as caught:
        overflowdb.read(path, schema)

    assert caught.value.path == str(path)
