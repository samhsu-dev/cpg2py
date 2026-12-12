"""Tests of the GraphSON reader on the export of the tiny sample
(cpg2py._formats.graphson).

test_graphson_read_matches_flatgraph_sample:
    The export of the tiny sample yields every node, property, edge,
    edge key and edge property of the flatgraph sample of the same
    program, except the empty lists that the export leaves out;
    EdgeProperty becomes VARIABLE.
test_graphson_read_values_follow_types_and_schema:
    g:Int32 values become int, JSON booleans and strings keep their
    type; a multi-valued property is a list, a single-valued property
    a single value.
test_graphson_read_graph_selects_reader:
    read_graph runs this reader for GraphFormat.GRAPHSON.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._formats import GraphFormat, flatgraph, graphson, read_graph
from cpg2py._formats.schema import JoernSchema


def _snapshot(storage: Storage) -> dict[str, Any]:
    """Node properties without empty lists, which GraphSON leaves out,
    and edges with edge keys and edge properties."""
    nodes = {
        n: {k: v for k, v in storage.node_properties(n).items() if v != []}
        for n in storage.nodes()
    }
    edges = {e: storage.edge_properties(e) for e in storage.edges()}
    return {"nodes": nodes, "edges": edges}


@pytest.fixture
def export(tiny_exp: Path) -> Path:
    return tiny_exp / "graphson" / "export.json"


@pytest.fixture
def tiny(export: Path, schema: JoernSchema) -> Storage:
    return Storage(graphson.read(export, schema))


def test_graphson_read_matches_flatgraph_sample(
    tiny: Storage, tiny_fg: Path, schema: JoernSchema
) -> None:
    expected = _snapshot(Storage(flatgraph.read(tiny_fg, schema)))

    assert _snapshot(tiny) == expected
    assert len(expected["edges"]) == 910


def test_graphson_read_values_follow_types_and_schema(
    tiny: Storage, node_by_property: Callable[..., str]
) -> None:
    meta = tiny.node_properties(
        node_by_property(tiny, "META_DATA", ("LANGUAGE", "PHP"))
    )
    greet = tiny.node_properties(node_by_property(tiny, "METHOD", ("NAME", "greet")))
    echo = node_by_property(tiny, "METHOD", ("NAME", "echo"))
    call = node_by_property(tiny, "CALL", ("NAME", "greet"))

    assert meta["OVERLAYS"][0] == "base"
    assert len(meta["OVERLAYS"]) == 6
    assert greet["LINE_NUMBER"] == 3
    assert greet["IS_EXTERNAL"] is False
    assert greet["SIGNATURE"] == ""
    assert tiny.node_property(echo, "IS_EXTERNAL") is True
    assert tiny.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]


@pytest.mark.parametrize("fmt", [GraphFormat.GRAPHSON, "graphson"])
def test_graphson_read_graph_selects_reader(
    export: Path, schema: JoernSchema, fmt: GraphFormat | str
) -> None:
    assert len(read_graph(export, fmt, schema).ids) == 193
