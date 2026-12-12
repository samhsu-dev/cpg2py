"""Tests of the GraphSON reader on written documents
(cpg2py._formats.graphson).

test_graphson_read_property_and_edge_type_unknown_to_schema:
    A property the schema lacks is a list only when a node holds more
    than one value; the edge property of an unknown edge type gets the
    key PROPERTY.
test_graphson_read_reference_and_empty_list_values:
    A reference property value becomes the node identifier string; a
    multi-valued property holding no value is an empty list.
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
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import graphson
from cpg2py._formats.schema import JoernSchema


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


def _edge(ends: tuple[int, int], label: str, value: Any = None) -> dict[str, Any]:
    """An edge between the (source, target) of ends; value, when
    given, is its edge property."""
    props = {}
    if value is not None:
        props["EdgeProperty"] = {"@type": "g:Property", "@value": value}
    return {
        "@type": "g:Edge",
        "id": _long(0),
        "label": label,
        "outV": _long(ends[0]),
        "inV": _long(ends[1]),
        "properties": props,
    }


def _graph(vertices: list[Any], edges: list[Any]) -> dict[str, Any]:
    return {"@value": {"vertices": vertices, "edges": edges}, "@type": "tinker:graph"}


def _write(tmp_path: Path, vertices: list[Any], edges: list[Any]) -> Path:
    path = tmp_path / "export.json"
    path.write_text(json.dumps(_graph(vertices, edges)), encoding="utf-8")
    return path


def test_graphson_read_property_and_edge_type_unknown_to_schema(
    tmp_path: Path,
) -> None:
    order = [{"@type": "g:Int32", "@value": 2}]
    vertices = [
        _vertex(1, "CALL", TAG=["a", "b"], ORDER=order),
        _vertex(2, "CALL", TAG=["c"]),
    ]
    path = _write(tmp_path, vertices, [_edge((1, 2), "FLOW", "x")])
    small = tmp_path / "schema.json"
    empty_schema = {"version": "t", "nodes": {}, "edges": {}, "defaults": {}}
    small.write_text(json.dumps(empty_schema), encoding="utf-8")
    storage = Storage(graphson.read(path, JoernSchema.from_json(small)))

    first = {"label": "CALL", "TAG": ["a", "b"], "ORDER": 2}
    assert storage.node_properties("1") == first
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


@pytest.mark.parametrize(
    "case",
    [
        ([_vertex(1, "CALL"), {"label": "CALL", "properties": {}}], [], "vertex 1"),
        (
            [_vertex(1, "CALL", ORDER=[{"@type": "g:Int32", "@value": "٣"}])],
            [],
            "vertex 0",
        ),
        ([_vertex(1, "CALL", NAME=["a", "b"])], [], "node 1: CALL.NAME"),
        (
            [_vertex(1, "CALL", ORDER=[{"@type": "g:Double", "@value": 1.5}])],
            [],
            "'g:Double'",
        ),
        ([_vertex(1, "CALL")], [_edge((1, 9), "AST")], "AST edge 1 -> 9"),
        ([_vertex(1, "CALL")], [_edge((1, 1), "AST"), {"label": "AST"}], "edge 1"),
    ],
)
def test_graphson_read_broken_file_raises_format_error(
    tmp_path: Path,
    schema: JoernSchema,
    case: tuple[list[Any], list[Any], str],
) -> None:
    vertices, edges, element = case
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
            _graph([_vertex(1, "CALL")], [_edge((1, 9), "AST")]),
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
    edge = _edge((1, 1), "AST")
    del edge["id"]
    path = _write(tmp_path, [_vertex(1, "CALL")], [edge])

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)


def test_graphson_read_edge_with_two_properties_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    edge = _edge((1, 1), "FLOW", "a")
    edge["properties"]["Other"] = {"@type": "g:Property", "@value": "b"}
    path = _write(tmp_path, [_vertex(1, "CALL")], [edge])

    with pytest.raises(FormatError) as excinfo:
        graphson.read(path, schema)

    assert excinfo.value.path == str(path)
