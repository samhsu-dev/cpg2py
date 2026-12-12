"""Tests of the OverflowDB reader on the sample files
(cpg2py._formats.overflowdb._reader).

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
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from cpg2py._abc import Storage
from cpg2py._formats import (
    GraphFormat,
    detect_format,
    flatgraph,
    read_graph,
)
from cpg2py._formats.schema import JoernSchema

# The nodes of tiny-odb-partial.bin with their properties.
_PARTIAL_NODES = {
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


def test_overflowdb_read_joern_sample(
    tiny_odb_partial: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
) -> None:
    storage = read_overflowdb(tiny_odb_partial, schema)

    nodes = {n: storage.node_properties(n) for n in storage.nodes()}
    edges = {e: storage.edge_properties(e) for e in storage.edges()}

    assert nodes == _PARTIAL_NODES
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


# What the Joern 4 file holds beyond the Joern 2 file. Joern 4 adds
# BINDING nodes with BINDS and REF edges, a TYPE and a TYPE_DECL "add"
# for the method add, a MODIFIER under each of the methods add, greet
# and run, and a REF edge from the identifier $this of the field
# initializer `$count = 0`, which both versions place in the
# constructor, to the parameter this.
_JOERN4_LABELS = {"BINDING": 2, "MODIFIER": 3, "TYPE": 1, "TYPE_DECL": 1}
_JOERN4_EDGE_TYPES = {"AST": 4, "BINDS": 2, "CONTAINS": 1, "REF": 4, "SOURCE_FILE": 1}

# (label, NAME) pairs only one file holds. Joern 2 names the temporary
# of `new Counter()` tmp0, Joern 4 run@tmp-0; the stub of the
# unresolved call $counter->add has parameters p0 to p2 in Joern 2 and
# p0, p1 in Joern 4, and that of <operator>.alloc none in Joern 2 and
# p0 in Joern 4.
_JOERN2_NAMES = {
    ("IDENTIFIER", "tmp0"): 3,
    ("LOCAL", "tmp0"): 1,
    ("METHOD_PARAMETER_IN", "p2"): 1,
    ("METHOD_PARAMETER_OUT", "p2"): 1,
}
_JOERN4_NAMES = {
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

# (label, CODE) pairs only one file holds. Joern 2 also stores the
# CODE "" for the block of `new Counter()`, writes the constructor call
# and method as Counter->__construct, and lists this among the
# parameters in the CODE of the method add.
_JOERN2_CODES = {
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
_JOERN4_CODES = {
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


def test_overflowdb_read_full_joern_sample(
    data_dir: Path,
    tiny_fg: Path,
    schema: JoernSchema,
    read_overflowdb: Callable[[Path, JoernSchema], Storage],
) -> None:
    odb = read_overflowdb(data_dir / "tiny-odb.bin", schema)
    fg = Storage(flatgraph.read(tiny_fg, schema))

    assert _labels(fg) - _labels(odb) == _JOERN4_LABELS
    assert not _labels(odb) - _labels(fg)
    assert _edge_types(fg) - _edge_types(odb) == _JOERN4_EDGE_TYPES
    assert not _edge_types(odb) - _edge_types(fg)
    assert _values(odb, "NAME") - _values(fg, "NAME") == _JOERN2_NAMES
    assert _values(fg, "NAME") - _values(odb, "NAME") == _JOERN4_NAMES
    assert _values(odb, "CODE") - _values(fg, "CODE") == _JOERN2_CODES
    assert _values(fg, "CODE") - _values(odb, "CODE") == _JOERN4_CODES


def test_overflowdb_read_graph_selects_reader(
    tiny_odb_partial: Path, schema: JoernSchema
) -> None:
    assert detect_format(tiny_odb_partial) is GraphFormat.OVERFLOWDB
    storage = Storage(read_graph(tiny_odb_partial, GraphFormat.OVERFLOWDB, schema))
    assert len(list(storage.nodes())) == 5
