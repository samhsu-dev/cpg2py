"""Tests of the GraphSON reader (cpg2py._formats.graphson).

test_graphson_read_matches_flatgraph_sample:
    The export of the tiny sample yields every node, property, edge,
    edge key and edge property of the flatgraph sample of the same
    program, except the empty lists that the export leaves out;
    EdgeProperty becomes VARIABLE.
test_graphson_read_values_follow_types_and_schema:
    g:Int32 values become int, JSON booleans and strings keep their
    type; a multi-valued property is a list, a single-valued property
    a single value.
test_graphson_read_property_and_edge_type_unknown_to_schema:
    A property the schema lacks is a list only when a node holds more
    than one value; the edge property of an unknown edge type gets the
    key PROPERTY.
test_graphson_read_reference_and_empty_list_values:
    A reference property value becomes the node identifier string; a
    multi-valued property holding no value is an empty list.
test_graphson_read_graph_selects_reader:
    read_graph runs this reader for GraphFormat.GRAPHSON.
test_graphson_read_broken_file_raises_format_error:
    A vertex without id, a single-valued property with two values, an
    unknown typed value, an edge to no node or an edge without outV
    raises FormatError naming the file and the broken element.
test_graphson_read_broken_document_raises_format_error:
    Invalid JSON, a document other than tinker:graph or one without
    vertices raises FormatError naming the file.
test_graphson_read_edge_without_id_raises_format_error:
    An edge that lacks only its id raises FormatError naming the file.
test_graphson_read_edge_with_two_properties_raises_format_error:
    An edge that holds two properties raises FormatError naming the
    file.
test_graphson_read_keeps_the_format_error_of_an_inner_step:
    A FormatError raised while the document, a vertex or an edge is
    read leaves with its own message and cause, not inside another
    FormatError.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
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


def _long(value: int) -> dict[str, Any]:
    return {"@type": "g:Int64", "@value": value}


def _vertex(nid: int, label: str, **props: list[Any]) -> dict[str, Any]:
    return {
        "@type": "g:Vertex",
        "id": _long(nid),
        "label": label,
        "properties": {
            name: {
                "@type": "g:VertexProperty",
                "id": _long(0),
                "@value": {"@type": "g:List", "@value": values},
            }
            for name, values in props.items()
        },
    }


def _edge(src: int, dst: int, label: str, value: Any = None) -> dict[str, Any]:
    props = {}
    if value is not None:
        props["EdgeProperty"] = {"@type": "g:Property", "@value": value}
    return {
        "@type": "g:Edge",
        "id": _long(0),
        "label": label,
        "outV": _long(src),
        "inV": _long(dst),
        "properties": props,
    }


def _graph(vertices: list[Any], edges: list[Any]) -> dict[str, Any]:
    return {"@value": {"vertices": vertices, "edges": edges}, "@type": "tinker:graph"}


def _write(tmp_path: Path, vertices: list[Any], edges: list[Any]) -> Path:
    path = tmp_path / "export.json"
    path.write_text(json.dumps(_graph(vertices, edges)), encoding="utf-8")
    return path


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
    meta = tiny.node_properties(node_by_property(tiny, "META_DATA", "LANGUAGE", "PHP"))
    greet = tiny.node_properties(node_by_property(tiny, "METHOD", "NAME", "greet"))
    echo = node_by_property(tiny, "METHOD", "NAME", "echo")
    call = node_by_property(tiny, "CALL", "NAME", "greet")

    assert meta["OVERLAYS"][0] == "base"
    assert len(meta["OVERLAYS"]) == 6
    assert greet["LINE_NUMBER"] == 3
    assert greet["IS_EXTERNAL"] is False
    assert greet["SIGNATURE"] == ""
    assert tiny.node_property(echo, "IS_EXTERNAL") is True
    assert tiny.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]


def test_graphson_read_property_and_edge_type_unknown_to_schema(
    tmp_path: Path,
) -> None:
    path = _write(
        tmp_path,
        [
            _vertex(
                1, "CALL", TAG=["a", "b"], ORDER=[{"@type": "g:Int32", "@value": 2}]
            ),
            _vertex(2, "CALL", TAG=["c"]),
        ],
        [_edge(1, 2, "FLOW", "x")],
    )
    small = tmp_path / "schema.json"
    small.write_text(
        json.dumps({"version": "t", "nodes": {}, "edges": {}, "defaults": {}}),
        encoding="utf-8",
    )
    storage = Storage(graphson.read(path, JoernSchema.from_json(small)))

    assert storage.node_properties("1") == {
        "label": "CALL",
        "TAG": ["a", "b"],
        "ORDER": 2,
    }
    assert storage.node_property("2", "TAG") == ["c"]
    assert storage.edge_properties(("1", "2", "FLOW", 0)) == {"PROPERTY": "x"}


def test_graphson_read_reference_and_empty_list_values(
    tmp_path: Path, schema: JoernSchema
) -> None:
    ref = next(
        (label, name)
        for label in schema.node_labels
        for name, spec in schema.properties(label).items()
        if spec.type.value == "ref" and spec.quantity.value != "multi"
    )
    path = _write(
        tmp_path,
        [
            _vertex(1, ref[0], **{ref[1]: [_long(2)]}),
            _vertex(2, "CALL", DYNAMIC_TYPE_HINT_FULL_NAME=[]),
        ],
        [],
    )
    storage = Storage(graphson.read(path, schema))

    assert storage.node_property("1", ref[1]) == "2"
    assert storage.node_property("2", "DYNAMIC_TYPE_HINT_FULL_NAME") == []


@pytest.mark.parametrize("fmt", [GraphFormat.GRAPHSON, "graphson"])
def test_graphson_read_graph_selects_reader(
    export: Path, schema: JoernSchema, fmt: GraphFormat | str
) -> None:
    assert len(read_graph(export, fmt, schema).ids) == 193


@pytest.mark.parametrize(
    ("vertices", "edges", "element"),
    [
        ([_vertex(1, "CALL"), {"label": "CALL", "properties": {}}], [], "vertex 1"),
        ([_vertex(1, "CALL", NAME=["a", "b"])], [], "node 1: CALL.NAME"),
        (
            [_vertex(1, "CALL", ORDER=[{"@type": "g:Double", "@value": 1.5}])],
            [],
            "'g:Double'",
        ),
        ([_vertex(1, "CALL")], [_edge(1, 9, "AST")], "AST edge 1 -> 9"),
        ([_vertex(1, "CALL")], [_edge(1, 1, "AST"), {"label": "AST"}], "edge 1"),
    ],
)
def test_graphson_read_broken_file_raises_format_error(
    tmp_path: Path,
    schema: JoernSchema,
    vertices: list[Any],
    edges: list[Any],
    element: str,
) -> None:
    path = _write(tmp_path, vertices, edges)

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)
    assert element in excinfo.value.message


@pytest.mark.parametrize(
    "text", ["{", '{"@type": "g:Map", "@value": []}', "[]", '{"@type": "tinker:graph"}']
)
def test_graphson_read_broken_document_raises_format_error(
    tmp_path: Path, schema: JoernSchema, text: str
) -> None:
    path = tmp_path / "export.json"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.parametrize(
    ("document", "message", "cause"),
    [
        (
            {"@type": "g:Map", "@value": []},
            "document type 'g:Map'",
            type(None),
        ),  # raised inside the document
        (
            _graph([_vertex(1, "CALL", NAME=["a", "b"])], []),
            "node 1: CALL.NAME holds 2 values",
            type(None),
        ),  # raised inside a vertex
        (
            _graph([_vertex(1, "CALL")], [_edge(1, 9, "AST")]),
            "AST edge 1 -> 9: no node",
            KeyError,
        ),  # raised inside an edge
    ],
)
def test_graphson_read_keeps_the_format_error_of_an_inner_step(
    tmp_path: Path, schema: JoernSchema, document: Any, message: str, cause: type
) -> None:
    path = tmp_path / "export.json"
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.message.startswith(message)
    assert type(excinfo.value.__cause__) is cause


def test_graphson_read_edge_without_id_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    edge = _edge(1, 1, "AST")
    del edge["id"]
    path = _write(tmp_path, [_vertex(1, "CALL")], [edge])

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)


def test_graphson_read_edge_with_two_properties_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    edge = _edge(1, 1, "FLOW", "a")
    edge["properties"]["Other"] = {"@type": "g:Property", "@value": "b"}
    path = _write(tmp_path, [_vertex(1, "CALL")], [edge])

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)
