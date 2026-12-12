"""Tests of the GraphML reader (cpg2py._formats.graphml).

test_graphml_read_matches_flatgraph_sample:
    The export of the tiny sample yields every node, single-valued
    property, edge, edge key and edge property of the flatgraph sample
    of the same program; the edge property key becomes VARIABLE, and
    an empty data element is "".
test_graphml_read_values_follow_key_types:
    Values become int, bool and str by the attr.type of their key;
    multi-valued properties are absent.
test_graphml_read_edge_type_unknown_to_schema:
    The edge property of an edge type the schema lacks gets the key
    PROPERTY; a node property the schema lacks stays a single value.
test_graphml_read_edge_before_its_nodes:
    An edge listed before its source and target nodes is read.
test_graphml_read_graph_selects_reader:
    read_graph runs this reader for GraphFormat.GRAPHML.
test_graphml_read_broken_file_raises_format_error:
    Malformed XML, a data element with an undeclared key, a bad typed
    value, a node without labelV or id, an edge without labelE or
    source, or an edge to no node raises FormatError naming the file.
test_graphml_read_unknown_attr_type_raises_format_error:
    A key whose attr.type is not string, int or boolean raises
    FormatError naming the file.
test_graphml_read_document_of_other_root_raises_format_error:
    Disabled reproduction: an XML document whose root element is not
    graphml raises FormatError naming the file.
test_graphml_read_edge_with_two_properties_raises_format_error:
    Disabled reproduction: an edge that holds two property data
    elements raises FormatError naming the file.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import GraphFormat, flatgraph, graphml, read_graph
from cpg2py._formats.schema import JoernSchema

_HEAD = (
    '<?xml version="1.0"?>\n'
    '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">\n'
    '<key id="labelV" for="node" attr.name="labelV" attr.type="string"/>\n'
    '<key id="labelE" for="edge" attr.name="labelE" attr.type="string"/>\n'
    '<key id="node__CALL__ORDER" for="node" attr.name="ORDER" attr.type="int"/>\n'
    '<key id="edge__FLOW__property" for="edge" attr.name="property"'
    ' attr.type="string"/>\n'
    '<graph id="G" edgedefault="directed">\n'
)
_NODE = '<node id="{}"><data key="labelV">CALL</data></node>\n'
_TAIL = "</graph>\n</graphml>\n"


def _snapshot(storage: Storage) -> dict[str, Any]:
    """Node properties without lists, which GraphML leaves out, and
    edges with edge keys and edge properties."""
    nodes = {
        n: {
            k: v
            for k, v in storage.node_properties(n).items()
            if not isinstance(v, list)
        }
        for n in storage.nodes()
    }
    edges = {e: storage.edge_properties(e) for e in storage.edges()}
    return {"nodes": nodes, "edges": edges}


def _by_prop(storage: Storage, label: str, key: str, value: Any) -> str:
    found = [
        n
        for n in storage.nodes()
        if storage.node_property(n, "label") == label
        and storage.node_property(n, key) == value
    ]
    assert len(found) == 1
    return found[0]


@pytest.fixture
def export(tiny_exp: Path) -> Path:
    return tiny_exp / "graphml" / "export.xml"


@pytest.fixture
def tiny(export: Path, schema: JoernSchema) -> Storage:
    return Storage(graphml.read(export, schema))


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "export.xml"
    path.write_text(_HEAD + body + _TAIL, encoding="utf-8")
    return path


def test_graphml_read_matches_flatgraph_sample(
    tiny: Storage, tiny_fg: Path, schema: JoernSchema
) -> None:
    expected = _snapshot(Storage(flatgraph.read(tiny_fg, schema)))
    block = str(schema.kind("BLOCK") << 32 | 5)

    assert _snapshot(tiny) == expected
    assert len(expected["edges"]) == 910
    call = str(schema.kind("CALL") << 32 | 12)
    # Parallel REACHING_DEF edges; the second has an empty data element.
    assert expected["edges"][(block, call, "REACHING_DEF", 0)] == {
        "VARIABLE": "<empty>"
    }
    assert expected["edges"][(block, call, "REACHING_DEF", 1)] == {"VARIABLE": ""}


def test_graphml_read_values_follow_key_types(tiny: Storage) -> None:
    meta = tiny.node_properties(_by_prop(tiny, "META_DATA", "LANGUAGE", "PHP"))
    greet = tiny.node_properties(_by_prop(tiny, "METHOD", "NAME", "greet"))
    echo = _by_prop(tiny, "METHOD", "NAME", "echo")
    call = tiny.node_properties(_by_prop(tiny, "CALL", "NAME", "greet"))

    assert greet["LINE_NUMBER"] == 3
    assert greet["IS_EXTERNAL"] is False
    assert tiny.node_property(echo, "IS_EXTERNAL") is True
    assert "OVERLAYS" not in meta
    assert "DYNAMIC_TYPE_HINT_FULL_NAME" not in call


def test_graphml_read_edge_type_unknown_to_schema(
    tmp_path: Path, schema: JoernSchema
) -> None:
    path = _write(
        tmp_path,
        '<node id="1"><data key="labelV">CALL</data>'
        '<data key="node__CALL__ORDER">2</data></node>\n'
        + _NODE.format(2)
        + '<edge source="1" target="2"><data key="labelE">FLOW</data>'
        '<data key="edge__FLOW__property">x</data></edge>\n',
    )
    small = tmp_path / "schema.json"
    small.write_text(
        json.dumps({"version": "t", "nodes": {}, "edges": {}, "defaults": {}}),
        encoding="utf-8",
    )
    storage = Storage(graphml.read(path, JoernSchema.from_json(small)))

    assert storage.edge_properties(("1", "2", "FLOW", 0)) == {"PROPERTY": "x"}
    assert storage.node_properties("1") == {"label": "CALL", "ORDER": 2}


def test_graphml_read_edge_before_its_nodes(
    tmp_path: Path, schema: JoernSchema
) -> None:
    path = _write(
        tmp_path,
        '<edge source="1" target="2"><data key="labelE">AST</data></edge>\n'
        + _NODE.format(1)
        + _NODE.format(2),
    )
    storage = Storage(graphml.read(path, schema))

    assert list(storage.edges()) == [("1", "2", "AST", 0)]


@pytest.mark.parametrize("fmt", [GraphFormat.GRAPHML, "graphml"])
def test_graphml_read_graph_selects_reader(
    export: Path, schema: JoernSchema, fmt: GraphFormat | str
) -> None:
    assert len(read_graph(export, fmt, schema).ids) == 193


@pytest.mark.parametrize(
    "body",
    [
        _NODE.format(1) + "<node",  # malformed XML
        '<node id="1"><data key="labelV">CALL</data>'
        '<data key="nokey">1</data></node>\n',
        '<node id="1"><data key="labelV">CALL</data>'
        '<data key="node__CALL__ORDER">x</data></node>\n',
        '<node id="1"><data key="node__CALL__ORDER">1</data></node>\n',
        '<node><data key="labelV">CALL</data></node>\n',
        _NODE.format(1) + _NODE.format(2) + '<edge source="1" target="2"></edge>\n',
        _NODE.format(1) + '<edge target="1"><data key="labelE">AST</data></edge>\n',
        _NODE.format(1)
        + '<edge source="1" target="9"><data key="labelE">AST</data></edge>\n',
    ],
)
def test_graphml_read_broken_file_raises_format_error(
    tmp_path: Path, schema: JoernSchema, body: str
) -> None:
    path = _write(tmp_path, body)

    with pytest.raises(FormatError) as excinfo:
        graphml.read(path, schema)

    assert excinfo.value.path == str(path)


def test_graphml_read_unknown_attr_type_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    path = tmp_path / "export.xml"
    path.write_text(
        _HEAD.replace('attr.type="int"', 'attr.type="date"') + _TAIL, encoding="utf-8"
    )

    with pytest.raises(FormatError) as excinfo:
        graphml.read(path, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.xfail(
    strict=True,
    reason="the GraphML reader does not check the root element and reads "
    "an XML document of another kind as an empty graph",
)
def test_graphml_read_document_of_other_root_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    path = tmp_path / "export.xml"
    path.write_text("<html/>", encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        graphml.read(path, schema)

    assert excinfo.value.path == str(path)


@pytest.mark.xfail(
    strict=True,
    reason="the GraphML reader stores every property data element of an "
    "edge under one property key, so the last of two values replaces the "
    "first",
)
def test_graphml_read_edge_with_two_properties_raises_format_error(
    tmp_path: Path, schema: JoernSchema
) -> None:
    other_key = (
        '<key id="edge__FLOW__other" for="edge" attr.name="other"'
        ' attr.type="string"/>\n'
    )
    path = tmp_path / "export.xml"
    path.write_text(
        _HEAD.replace("<graph id", other_key + "<graph id")
        + _NODE.format(1)
        + '<edge source="1" target="1"><data key="labelE">FLOW</data>'
        '<data key="edge__FLOW__property">a</data>'
        '<data key="edge__FLOW__other">b</data></edge>\n' + _TAIL,
        encoding="utf-8",
    )

    with pytest.raises(FormatError) as excinfo:
        graphml.read(path, schema)

    assert excinfo.value.path == str(path)
