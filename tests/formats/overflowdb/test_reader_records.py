"""Tests of the OverflowDB reader on record values and incidence
(cpg2py._formats.overflowdb._reader).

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
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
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


# Properties of the record of node 10, each as [type id, value]: one
# value of every type the reader decodes.
_FIRST_PROPS = {
    STRINGS["NAME"]: [1, "f"],
    STRINGS["LINE_NUMBER"]: [4, 3],
    STRINGS["DYNAMIC_TYPE_HINT_FULL_NAME"]: [20, [[1, "a"]]],
    STRINGS["X_BOOL"]: [0, True],
    STRINGS["X_FLOAT"]: [7, 1.5],
    STRINGS["X_CHAR"]: [11, 65],
    STRINGS["X_BYTES"]: [12, [1, 2]],
    STRINGS["X_CHARS"]: [18, [104, 105]],
    STRINGS["X_REF"]: [9, 11],
    STRINGS["X_LIST"]: [8, [[5, 1], [5, 2]]],
    STRINGS["X_ONE"]: [8, [[1, "only"]]],
}


def _reaching_defs(other: int) -> list[Any]:
    """Two parallel REACHING_DEF edges to or from the node other with
    the edge properties $x and $y: edge type, count, then (other node,
    edge properties) per edge."""
    var = STRINGS["VAR"]
    edges = [other, {var: [1, "$x"]}, other, {var: [1, "$y"]}]
    return [STRINGS["REACHING_DEF"], 2, *edges]


# A self-loop of node 10 with an integer edge property, as the values
# after the count of edge types of one direction.
_SELF_LOOP = [STRINGS["X_EDGE"], 1, 10, {STRINGS["VAR"]: [4, 7]}]

# Record of node 10: identifier, label, properties, three outgoing edge
# types, one incoming edge type.
_FIRST_RECORD = [
    10,
    STRINGS["CALL"],
    _FIRST_PROPS,
    3,
    *_reaching_defs(11),
    *[STRINGS["AST"], 1, 11, {}],
    *_SELF_LOOP,
    1,
    *_SELF_LOOP,
]

# Record of node 11: no outgoing edge, two incoming edge types.
_SECOND_RECORD = [
    11,
    STRINGS["CALL"],
    {STRINGS["NAME"]: [1, "g"], STRINGS["DYNAMIC_TYPE_HINT_FULL_NAME"]: [20, []]},
    0,
    2,
    *_reaching_defs(10),
    *[STRINGS["AST"], 1, 10, {}],
]

# The properties the two records read as.
_FIRST_READ = {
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
_SECOND_READ = {
    **CALL_DEFAULTS,
    "label": "CALL",
    "NAME": "g",
    "DYNAMIC_TYPE_HINT_FULL_NAME": [],
}


def test_overflowdb_read_values_and_edges(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
    write_cpg_bin: Callable[[Path, bytes], Path],
) -> None:
    records = {10: odb.pack(*_FIRST_RECORD), 11: odb.pack(*_SECOND_RECORD)}
    path = write_cpg_bin(tmp_path, odb.graph(records, STRINGS))

    storage = read_overflowdb(path, schema)

    assert storage.node_properties("10") == _FIRST_READ
    assert storage.node_properties("11") == _SECOND_READ
    assert {e: storage.edge_properties(e) for e in storage.edges()} == {
        ("10", "11", "REACHING_DEF", 0): {"VARIABLE": "$x"},
        ("10", "11", "REACHING_DEF", 1): {"VARIABLE": "$y"},
        ("10", "11", "AST", 0): {},
        ("10", "10", "X_EDGE", 0): {"PROPERTY": 7},
    }


def test_overflowdb_read_incoming_order(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
    write_cpg_bin: Callable[[Path, bytes], Path],
) -> None:
    call, ast, cfg = (STRINGS[name] for name in ("CALL", "AST", "CFG"))
    records = {
        1: odb.pack(1, call, {}, 2, ast, 1, 3, {}, cfg, 2, 3, {}, 3, {}, 0),
        2: odb.pack(2, call, {}, 1, cfg, 1, 3, {}, 0),
        # Incoming CFG edges from 2, then the two from 1, then AST.
        3: odb.pack(3, call, {}, 0, 2, cfg, 3, 2, {}, 1, {}, 1, {}, ast, 1, 1, {}),
    }
    path = write_cpg_bin(tmp_path, odb.graph(records, STRINGS))

    storage = read_overflowdb(path, schema)

    found = [(e[0], e[2], e[3]) for e in storage.in_edges("3")]
    assert found == [("2", "CFG", 0), ("1", "CFG", 0), ("1", "CFG", 1), ("1", "AST", 0)]
    assert all(e[1] == "3" for e in storage.in_edges("3"))
