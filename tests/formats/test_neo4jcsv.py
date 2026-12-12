"""Tests of the neo4jcsv reader (cpg2py._formats.neo4jcsv).

test_neo4jcsv_read_matches_flatgraph_sample:
    The export of the tiny sample yields every node, property, edge,
    edge key and edge property of the flatgraph sample of the same
    program, except the empty lists that the export leaves out; the
    edge property column becomes VARIABLE, and an empty edge property
    cell is "".
test_neo4jcsv_read_cells_follow_header_types_and_schema:
    Cells become int, bool and str by their header type; a list cell
    splits at ";"; an empty cell is absent, except for a required
    single-valued property, which takes the schema default.
test_neo4jcsv_read_property_and_edge_type_unknown_to_schema:
    A property the schema lacks is a list only when a node holds more
    than one value; the edge property of an unknown edge type gets the
    key PROPERTY.
test_neo4jcsv_read_non_string_edge_property_column:
    An empty cell of an int edge property column leaves the edge
    without the property; a filled one becomes an int.
test_neo4jcsv_read_cell_of_131073_characters:
    A cell longer than the default field size limit of the csv module
    is read whole, and the limit is the one found before the read.
test_neo4jcsv_read_graph_selects_reader:
    read_graph runs this reader for GraphFormat.NEO4J_CSV.
test_neo4jcsv_read_broken_folder_raises_format_error:
    A missing column, a missing data file, a short row, a bad cell, an
    unknown column type or an edge to no node raises FormatError naming
    the broken file.
test_neo4jcsv_read_broken_edge_columns_raise_format_error:
    Two edge property columns, or a bad cell of an int edge property
    column, raise FormatError naming the broken file.
test_neo4jcsv_read_folder_without_node_header_raises_format_error:
    A folder without a file named nodes_<label>_header.csv, empty or
    holding only edge files, raises FormatError naming the folder.
test_neo4jcsv_read_graph_missing_folder_raises_os_error:
    read_graph of a path that does not exist, or of a file, under the
    format neo4jcsv, raises OSError naming the path.
"""

from __future__ import annotations

import csv
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cpg2py._abc import Storage
from cpg2py._exceptions import FormatError
from cpg2py._formats import GraphFormat, flatgraph, neo4jcsv, read_graph
from cpg2py._formats.schema import JoernSchema


def _snapshot(storage: Storage) -> dict[str, Any]:
    """Node properties without empty lists, which neo4jcsv leaves out,
    and edges with edge keys and edge properties."""
    nodes = {
        n: {k: v for k, v in storage.node_properties(n).items() if v != []}
        for n in storage.nodes()
    }
    edges = {e: storage.edge_properties(e) for e in storage.edges()}
    return {"nodes": nodes, "edges": edges}


@pytest.fixture
def folder(tiny_exp: Path) -> Path:
    return tiny_exp / "neo4jcsv"


@pytest.fixture
def tiny(folder: Path, schema: JoernSchema) -> Storage:
    return Storage(neo4jcsv.read(folder, schema))


def test_neo4jcsv_read_matches_flatgraph_sample(
    tiny: Storage, tiny_fg: Path, schema: JoernSchema
) -> None:
    expected = _snapshot(Storage(flatgraph.read(tiny_fg, schema)))
    block = str(schema.kind("BLOCK") << 32 | 5)

    assert _snapshot(tiny) == expected
    assert len(expected["edges"]) == 910
    call = str(schema.kind("CALL") << 32 | 12)
    # Parallel REACHING_DEF edges; the second has an empty cell.
    assert expected["edges"][(block, call, "REACHING_DEF", 0)] == {
        "VARIABLE": "<empty>"
    }
    assert expected["edges"][(block, call, "REACHING_DEF", 1)] == {"VARIABLE": ""}


def test_neo4jcsv_read_cells_follow_header_types_and_schema(
    tiny: Storage, node_by_property: Callable[..., str]
) -> None:
    meta = tiny.node_properties(node_by_property(tiny, "META_DATA", "LANGUAGE", "PHP"))
    greet = tiny.node_properties(node_by_property(tiny, "METHOD", "NAME", "greet"))
    echo = node_by_property(tiny, "METHOD", "NAME", "echo")
    call = node_by_property(tiny, "CALL", "NAME", "greet")
    assign = tiny.node_properties(
        node_by_property(tiny, "CALL", "CODE", '$text = "Hello, " . $name')
    )

    assert meta["OVERLAYS"][0] == "base"
    assert len(meta["OVERLAYS"]) == 6
    assert "HASH" not in meta
    assert greet["LINE_NUMBER"] == 3
    assert greet["IS_EXTERNAL"] is False
    assert greet["SIGNATURE"] == ""  # empty cell, PropertyQuantity.ONE default
    assert "COLUMN_NUMBER" not in greet
    assert tiny.node_property(echo, "IS_EXTERNAL") is True
    assert tiny.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]
    assert "DYNAMIC_TYPE_HINT_FULL_NAME" not in assign


def test_neo4jcsv_read_property_and_edge_type_unknown_to_schema(
    folder: Path, tmp_path: Path, node_by_property: Callable[..., str]
) -> None:
    small = tmp_path / "schema.json"
    small.write_text(
        json.dumps({"version": "t", "nodes": {}, "edges": {}, "defaults": {}}),
        encoding="utf-8",
    )
    storage = Storage(neo4jcsv.read(folder, JoernSchema.from_json(small)))
    meta = storage.node_properties(
        node_by_property(storage, "META_DATA", "LANGUAGE", "PHP")
    )
    call = node_by_property(storage, "CALL", "NAME", "greet")

    assert len(meta["OVERLAYS"]) == 6
    assert storage.node_property(call, "NAME") == "greet"
    # DYNAMIC_TYPE_HINT_FULL_NAME holds two values on some node.
    assert storage.node_property(call, "DYNAMIC_TYPE_HINT_FULL_NAME") == ["greet"]
    reaching = [
        storage.edge_properties(e) for e in storage.edges() if e[2] == "REACHING_DEF"
    ]
    assert {"PROPERTY"} == {k for props in reaching for k in props}


def _small_folder(tmp_path: Path, edge_header: str, edge_rows: str) -> Path:
    """Two CALL nodes and one FLOW edge file."""
    files = {
        "nodes_CALL_header.csv": ":ID,:LABEL,NAME:string\n",
        "nodes_CALL_data.csv": "1,CALL,a\n2,CALL,b\n",
        "edges_FLOW_header.csv": edge_header,
        "edges_FLOW_data.csv": edge_rows,
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_neo4jcsv_read_non_string_edge_property_column(
    tmp_path: Path, schema: JoernSchema
) -> None:
    folder = _small_folder(
        tmp_path, ":START_ID,:END_ID,:TYPE,WEIGHT:int\n", "1,2,FLOW,\n2,1,FLOW,7\n"
    )
    storage = Storage(neo4jcsv.read(folder, schema))

    assert storage.edge_properties(("1", "2", "FLOW", 0)) == {}
    assert storage.edge_properties(("2", "1", "FLOW", 0)) == {"PROPERTY": 7}


def test_neo4jcsv_read_cell_of_131073_characters(
    tmp_path: Path, schema: JoernSchema
) -> None:
    text = "a" * 131073
    folder = _small_folder(
        tmp_path, ":START_ID,:END_ID,:TYPE,NOTE:string\n", f"1,2,FLOW,{text}\n"
    )
    limit = csv.field_size_limit()

    storage = Storage(neo4jcsv.read(folder, schema))

    assert storage.edge_properties(("1", "2", "FLOW", 0)) == {"PROPERTY": text}
    assert csv.field_size_limit() == limit


@pytest.mark.parametrize(
    ("edge_header", "edge_rows", "broken"),
    [
        (":START_ID,:END_ID,:TYPE,A,B\n", "1,2,FLOW,x,y\n", "edges_FLOW_header.csv"),
        (":START_ID,:END_ID,:TYPE,W:int\n", "1,2,FLOW,x\n", "edges_FLOW_data.csv"),
    ],
)
def test_neo4jcsv_read_broken_edge_columns_raise_format_error(
    tmp_path: Path, schema: JoernSchema, edge_header: str, edge_rows: str, broken: str
) -> None:
    folder = _small_folder(tmp_path, edge_header, edge_rows)

    with pytest.raises(FormatError) as excinfo:
        neo4jcsv.read(folder, schema)

    assert excinfo.value.path == str(folder / broken)


@pytest.mark.parametrize("fmt", [GraphFormat.NEO4J_CSV, "neo4jcsv"])
def test_neo4jcsv_read_graph_selects_reader(
    folder: Path, schema: JoernSchema, fmt: GraphFormat | str
) -> None:
    assert len(read_graph(folder, fmt, schema).ids) == 193


def _edit(name: str, change: Callable[[str], str]) -> Callable[[Path], str]:
    """Rewrite one file of the folder; return its name."""

    def apply(folder: Path) -> str:
        path = folder / name
        path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
        return name

    return apply


def _remove(name: str) -> Callable[[Path], str]:
    def apply(folder: Path) -> str:
        (folder / name).unlink()
        return name

    return apply


@pytest.mark.parametrize(
    "corrupt",
    [
        _edit("nodes_METHOD_header.csv", lambda t: t.replace(":ID,", "ID,")),
        _edit("nodes_METHOD_header.csv", lambda t: t.replace(":LABEL,", "LABEL,")),
        _edit("nodes_METHOD_header.csv", lambda t: t.replace(":int", ":date", 1)),
        _edit("nodes_METHOD_header.csv", lambda t: ""),
        _remove("nodes_METHOD_data.csv"),
        _edit("nodes_METHOD_data.csv", lambda t: t.replace(",add,", ",", 1)),
        _edit("nodes_METHOD_data.csv", lambda t: t.replace(",false,13,", ",no,13,")),
        _edit("nodes_METHOD_data.csv", lambda t: t.replace(",false,13,", ",false,x,")),
        _edit("edges_AST_header.csv", lambda t: t.replace(":END_ID", "END")),
        _edit("edges_AST_data.csv", lambda t: "1,2,AST\n" + t),
        _edit("edges_AST_data.csv", lambda t: "1,2\n" + t),
    ],
)
def test_neo4jcsv_read_broken_folder_raises_format_error(
    folder: Path, tmp_path: Path, schema: JoernSchema, corrupt: Any
) -> None:
    broken = tmp_path / "neo4jcsv"
    shutil.copytree(folder, broken)
    name = corrupt(broken)

    with pytest.raises(FormatError) as excinfo:
        neo4jcsv.read(broken, schema)

    assert excinfo.value.path == str(broken / name)


@pytest.mark.parametrize(
    "files",
    [
        pytest.param({}, id="empty-folder"),
        pytest.param(
            {
                "edges_AST_header.csv": ":START_ID,:END_ID,:TYPE\n",
                "edges_AST_data.csv": "",
            },
            id="only-edge-files",
        ),
        pytest.param({"nodes_METHOD_data.csv": "1,METHOD\n"}, id="only-data-file"),
    ],
)
def test_neo4jcsv_read_folder_without_node_header_raises_format_error(
    tmp_path: Path, schema: JoernSchema, files: dict[str, str]
) -> None:
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")

    with pytest.raises(FormatError) as excinfo:
        neo4jcsv.read(tmp_path, schema)

    assert excinfo.value.path == str(tmp_path)
    assert "nodes_<label>_header.csv" in excinfo.value.message


@pytest.mark.parametrize(
    "name",
    [
        "missing",  # no such path
        "file.csv",  # a file, not a folder
    ],
)
def test_neo4jcsv_read_graph_missing_folder_raises_os_error(
    tmp_path: Path, schema: JoernSchema, name: str
) -> None:
    (tmp_path / "file.csv").write_text(":ID\n", encoding="utf-8")

    with pytest.raises(OSError) as excinfo:
        read_graph(tmp_path / name, GraphFormat.NEO4J_CSV, schema)

    assert excinfo.value.filename == str(tmp_path / name)
