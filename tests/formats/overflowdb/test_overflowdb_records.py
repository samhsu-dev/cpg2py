"""Tests of the OverflowDB reader on record values and incidence
(cpg2py._formats.overflowdb).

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


def test_overflowdb_read_values_and_edges(
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
    write_cpg_bin: Callable[[Path, bytes], Path],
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
    path = write_cpg_bin(tmp_path, odb.graph({10: first, 11: second}, STRINGS))

    storage = read_overflowdb(path, schema)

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
    odb: Any,
    tmp_path: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
    write_cpg_bin: Callable[[Path, bytes], Path],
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
    path = write_cpg_bin(tmp_path, odb.graph(records, STRINGS))

    storage = read_overflowdb(path, schema)

    assert list(storage.in_edges("3")) == [
        ("2", "3", "CFG", 0),
        ("1", "3", "CFG", 0),
        ("1", "3", "CFG", 1),
        ("1", "3", "AST", 0),
    ]
