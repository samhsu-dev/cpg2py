"""Tests of the graph loaders (cpg2py._loaders).

test_load_cpg_graph_loads_csv_builds_nodes_and_edges:
    Each CSV column becomes a property of its node or edge.
test_load_cpg_graph_loads_csv_returns_cpg_graph:
    The result is a CpgGraph over a new storage.
test_load_cpg_graph_skips_rows_without_id_node_is_not_added:
    A node row without an identifier adds no node.
test_load_cpg_graph_warns_logs_each_anomaly:
    Each duplicate node, duplicate edge and created edge endpoint logs
    one warning to the cpg2py logger.
test_load_cpg_graph_warns_logger_above_warning_shows_nothing:
    With the cpg2py logger at ERROR the same graph loads and no record
    is emitted.
test_load_cpg_graph_missing_file_raises_os_error:
    An absent node file or edge file raises OSError.
test_load_cpg_graph_typed_edge_columns_reads_endpoints:
    start, end and type name the edge, each by its plain header or
    else by its :str header; with both, the plain header wins.
test_load_cpg_graph_key_column_sets_edge_key:
    A key:int cell sets the edge key and is no property; empty is 0.
test_load_cpg_graph_key_column_not_integer_raises_value_error:
    A key:int cell that is not an integer raises ValueError.
test_load_cpg_graph_key_column_repeated_key_overwrites_properties:
    A second row with the same nonzero key adds no edge and its cells
    replace the properties.
test_save_tsv_round_trip_keeps_graph_as_text:
    load_cpg_graph reads back the nodes, edges and keys; values as text.
test_save_tsv_loaded_csv_pair_reads_back_unchanged:
    A loaded CSV pair, saved and loaded again, gives the same nodes,
    edges and properties.
test_save_tsv_headers_put_identifier_columns_first:
    id:int, then start, end, type, key:int lead; others in first use.
test_save_tsv_all_keys_zero_omits_key_column:
    Without a nonzero edge key the edge file has no key:int column.
test_save_tsv_key_property_writes_key_column:
    An edge property key:int keeps the key:int column; read back, the
    property becomes the edge key only.
test_save_tsv_empty_storage_writes_header_rows:
    An empty storage gives the identifier header rows only.
test_save_tsv_identifier_property_conflict_raises_value_error:
    An identifier property unlike its identifier raises ValueError
    and writes no file.
test_save_tsv_value_not_json_serializable_raises_type_error:
    A value without JSON text raises TypeError and writes no file.
test_save_tsv_unwritable_path_raises_os_error:
    A path in an absent folder raises OSError.
test_load_storage_flatgraph_reads_base_layer:
    The flatgraph sample, by detection, format name or GraphFormat,
    becomes a new Storage with the nodes and edges of read_graph.
test_load_storage_json_reads_graph:
    A JSON file, detected or named, given as a Path or a str, becomes
    a new Storage with its nodes, edges and properties.
test_load_storage_json_missing_file_raises_os_error:
    An absent JSON file raises OSError.
test_load_storage_phpjoern_csv_matches_load_cpg_graph:
    A folder with nodes.csv and rels.csv, detected or named
    "phpjoern-csv", loads as load_cpg_graph loads the pair.
test_load_storage_passes_schema_to_reader:
    The schema argument, not the bundled schema, names the edge
    property of the reader.
test_load_storage_unknown_format_name_raises_value_error:
    A format name no GraphFormat has, "csv" included, raises
    ValueError.
test_load_storage_undetectable_raises_format_error:
    A file that matches no format raises FormatError.
test_save_flatgraph_round_trip_keeps_storage:
    save_flatgraph of a read flatgraph, with the bundled or a given
    schema, writes a file that reads back with the same nodes, edges
    and properties, and returns an empty map.
test_save_flatgraph_positional_schema_raises_type_error:
    The schema is a keyword argument; a third positional argument
    raises TypeError and writes no file.
test_save_flatgraph_new_node_returns_changed_identifier:
    A node added under an identifier of no position appears in the
    returned map.
test_save_flatgraph_schema_problem_raises_before_writing:
    A storage that fails the schema check raises SchemaError and
    leaves the path absent.
test_load_storage_export_folder_reads_its_export_file:
    Disabled reproduction: load_storage of a folder whose only graph
    file is export.xml or export.json reads the 193 nodes and 910
    edges of that file.
test_save_tsv_cell_of_131073_characters_reads_back_unchanged:
    Disabled reproduction: a string value of 131073 characters that
    save_tsv wrote comes back from load_cpg_graph unchanged.
test_save_tsv_value_holding_itself_raises_type_error:
    Disabled reproduction: a list value that holds itself raises
    TypeError and writes no file.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py import (
    CpgGraph,
    FormatError,
    GraphFormat,
    JoernSchema,
    SchemaError,
    load_cpg_graph,
    load_storage,
    save_flatgraph,
    save_tsv,
)
from cpg2py._abc import Storage
from cpg2py._formats import read_graph


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _expected(directory: Path) -> Any:
    return json.loads((directory / "expected.json").read_text(encoding="utf-8"))


def _load(directory: Path) -> CpgGraph:
    return load_cpg_graph(directory / "nodes.csv", directory / "edges.csv")


def _edge_ids(storage: Storage) -> list[list[str | int]]:
    return [list(eid) for eid in sorted(storage.edges())]


# load_cpg_graph: loading


@pytest.mark.parametrize(
    "case",
    [
        "basic_columns",  # id:int column, typed rows
        "id_column_without_type",  # plain id column
        "parallel_edges",  # two edge types between one pair
        "header_only",  # no data row in either file
        "duplicate_rows_overwrite",  # repeated node and edge rows
        "endpoints_without_node_rows",  # edge ends missing from nodes
        "both_id_columns",  # id:int wins over id
    ],
)
def test_load_cpg_graph_loads_csv_builds_nodes_and_edges(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    case: str,
) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", case)

    graph = _load(directory)

    assert graph_snapshot(graph.storage) == _expected(directory)


def test_load_cpg_graph_loads_csv_returns_cpg_graph(data_dir: Path) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")

    graph = _load(directory)

    assert isinstance(graph, CpgGraph)
    assert graph.node("1").name == "node1"
    assert graph.edge("1", "2", "PARENT_OF").variable == "x"


@pytest.mark.parametrize(
    "case",
    [
        "short_row",  # row with fewer cells than the header
        "no_id_column",  # neither id:int nor id in the header
    ],
)
def test_load_cpg_graph_skips_rows_without_id_node_is_not_added(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_skips_rows_without_id", case)

    graph = _load(directory)

    assert sorted(graph.storage.nodes()) == _expected(directory)["nodes"]


# load_cpg_graph: warnings


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_load_cpg_graph_warns_logs_each_anomaly(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_warns", case)
    expected = _expected(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory)

    assert sorted(graph.storage.nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]
    assert [r.levelno for r in caplog.records] == [logging.WARNING] * len(
        expected["warning_mentions"]
    )
    for record, mentions in zip(caplog.records, expected["warning_mentions"]):
        assert record.name == "cpg2py"
        assert all(text in record.getMessage() for text in mentions)


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_load_cpg_graph_warns_logger_above_warning_shows_nothing(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_warns", case)
    expected = _expected(directory)

    with caplog.at_level(logging.ERROR, logger="cpg2py"):
        graph = _load(directory)

    assert caplog.records == []
    assert sorted(graph.storage.nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]


# load_cpg_graph: errors


@pytest.mark.parametrize(
    "missing",
    [
        "nodes.csv",  # node file absent
        "edges.csv",  # edge file absent
    ],
)
def test_load_cpg_graph_missing_file_raises_os_error(
    data_dir: Path, tmp_path: Path, missing: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    files = {"nodes.csv": directory / "nodes.csv", "edges.csv": directory / "edges.csv"}
    files[missing] = tmp_path / "absent.csv"

    with pytest.raises(OSError):
        load_cpg_graph(files["nodes.csv"], files["edges.csv"])


# load_cpg_graph: edge columns


@pytest.mark.parametrize(
    "case",
    [
        "plain_headers",  # start, end, type
        "str_headers",  # start:str, end:str, type:str
        "no_edge_columns",  # neither header: each part is "None"
        "both_forms",  # plain and :str header per column: plain wins
        "mixed_forms",  # start and type plain, end:str
    ],
)
def test_load_cpg_graph_typed_edge_columns_reads_endpoints(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "load_cpg_graph_typed_edge_columns", case)

    graph = _load(directory)

    assert _edge_ids(graph.storage) == _expected(directory)["edges"]


# load_cpg_graph: edge key column


def _write_pair(tmp_path: Path, nodes: str, edges: str) -> tuple[Path, Path]:
    node_csv, edge_csv = tmp_path / "nodes.csv", tmp_path / "edges.csv"
    node_csv.write_text(nodes, encoding="utf-8")
    edge_csv.write_text(edges, encoding="utf-8")
    return node_csv, edge_csv


def test_load_cpg_graph_key_column_sets_edge_key(tmp_path: Path) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        "start\tend\ttype\tkey:int\n1\t2\tR\t0\n1\t2\tR\t3\n1\t2\tS\t\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert _edge_ids(storage) == [
        ["1", "2", "R", 0],
        ["1", "2", "R", 3],
        ["1", "2", "S", 0],
    ]
    assert storage.edge_properties(("1", "2", "R", 3)) == {
        "start": "1",
        "end": "2",
        "type": "R",
    }


def test_load_cpg_graph_key_column_not_integer_raises_value_error(
    tmp_path: Path,
) -> None:
    pair = _write_pair(
        tmp_path, "id:int\n1\n", "start\tend\ttype\tkey:int\n1\t1\tR\tx\n"
    )

    with pytest.raises(ValueError):
        load_cpg_graph(*pair)


def test_load_cpg_graph_key_column_repeated_key_overwrites_properties(
    tmp_path: Path,
) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        "start\tend\ttype\tkey:int\tvar\n1\t2\tR\t2\ta\n1\t2\tR\t2\tb\n",
    )

    storage = load_cpg_graph(*pair).storage

    assert list(storage.edges()) == [("1", "2", "R", 2)]
    assert storage.edge_property(("1", "2", "R", 2), "var") == "b"


# save_tsv


def _sample() -> Storage:
    storage = Storage()
    storage.add_node("1")
    storage.add_node("2")
    storage.add_node("3")
    storage.set_node_properties("1", {"id:int": "1", "name": "main", "line": 7})
    storage.set_node_properties("2", {"name": 'a\tb\nc "q" \r', "flags": ["x", "y"]})
    storage.set_node_properties("3", {"done": True, "none": None})
    storage.add_edge("1", "2", "PARENT_OF")
    storage.set_edge_properties(
        ("1", "2", "PARENT_OF"), {"type": "PARENT_OF", "var": "v"}
    )
    storage.add_edge("1", "2", "PARENT_OF")
    storage.add_edge("2", "3", "FLOWS_TO")
    return storage


def test_save_tsv_round_trip_keeps_graph_as_text(tmp_path: Path) -> None:
    source = _sample()

    save_tsv(source, tmp_path / "n.csv", str(tmp_path / "e.csv"))
    back = load_cpg_graph(tmp_path / "n.csv", tmp_path / "e.csv").storage

    assert list(back.nodes()) == ["1", "2", "3"]
    assert list(back.edges()) == list(source.edges())
    assert back.node_properties("1") == {
        "id:int": "1",
        "name": "main",
        "line": "7",
        "flags": "",
        "done": "",
        "none": "",
    }
    assert back.node_properties("2") == {
        "id:int": "2",
        "name": 'a\tb\nc "q" \r',
        "line": "",
        "flags": '["x", "y"]',
        "done": "",
        "none": "",
    }
    assert back.node_property("3", "done") == "True"
    assert back.node_property("3", "none") == ""
    assert back.edge_properties(("1", "2", "PARENT_OF", 1)) == {
        "start": "1",
        "end": "2",
        "type": "PARENT_OF",
        "var": "",
    }
    assert back.edge_property(("1", "2", "PARENT_OF", 0), "var") == "v"


def test_save_tsv_loaded_csv_pair_reads_back_unchanged(
    data_dir: Path, tmp_path: Path
) -> None:
    directory = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    nodes, edges = str(directory / "nodes.csv"), str(directory / "edges.csv")
    source = load_cpg_graph(nodes, edges).storage
    expected, node_order = _snapshot(source), list(source.nodes())

    save_tsv(source, str(tmp_path / "n.csv"), tmp_path / "e.csv")
    back = load_cpg_graph(tmp_path / "n.csv", str(tmp_path / "e.csv")).storage

    assert len(node_order) == 2
    assert _snapshot(source) == expected
    assert _snapshot(back) == expected
    assert list(back.nodes()) == node_order
    assert list(back.edges()) == list(source.edges())


def test_save_tsv_headers_put_identifier_columns_first(tmp_path: Path) -> None:
    save_tsv(_sample(), tmp_path / "n.csv", tmp_path / "e.csv")

    node_header = (tmp_path / "n.csv").read_text(encoding="utf-8").split("\n")[0]
    edge_header = (tmp_path / "e.csv").read_text(encoding="utf-8").split("\n")[0]
    assert node_header == "id:int\tname\tline\tflags\tdone\tnone"
    assert edge_header == "start\tend\ttype\tkey:int\tvar"


def test_save_tsv_all_keys_zero_omits_key_column(tmp_path: Path) -> None:
    storage = _sample()
    storage.remove_edge(("1", "2", "PARENT_OF", 1))

    save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")

    edge_header = (tmp_path / "e.csv").read_text(encoding="utf-8").split("\n")[0]
    assert edge_header == "start\tend\ttype\tvar"


def test_save_tsv_key_property_writes_key_column(tmp_path: Path) -> None:
    storage = _sample()
    storage.remove_edge(("1", "2", "PARENT_OF", 1))
    storage.set_edge_property(("2", "3", "FLOWS_TO"), "key:int", 0)

    save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    back = load_cpg_graph(tmp_path / "n.csv", tmp_path / "e.csv").storage

    edge_header = (tmp_path / "e.csv").read_text(encoding="utf-8").split("\n")[0]
    assert edge_header == "start\tend\ttype\tkey:int\tvar"
    assert list(back.edges()) == list(storage.edges())
    assert "key:int" not in back.edge_properties(("2", "3", "FLOWS_TO"))


def test_save_tsv_empty_storage_writes_header_rows(tmp_path: Path) -> None:
    save_tsv(Storage(), tmp_path / "n.csv", tmp_path / "e.csv")

    assert (tmp_path / "n.csv").read_text(encoding="utf-8") == "id:int\n"
    assert (tmp_path / "e.csv").read_text(encoding="utf-8") == "start\tend\ttype\n"


@pytest.mark.parametrize(
    ("kind", "key", "value"),
    [
        ("node", "id:int", "9"),  # node id column differs from node "1"
        ("edge", "start", "9"),  # source column differs from "1"
        ("edge", "end", "9"),  # target column differs from "2"
        ("edge", "type", "CALL"),  # edge type column differs
        ("edge", "key:int", "5"),  # edge key column differs from 0
    ],
)
def test_save_tsv_identifier_property_conflict_raises_value_error(
    tmp_path: Path, kind: str, key: str, value: str
) -> None:
    storage = _sample()
    if kind == "node":
        storage.set_node_property("1", key, value)
    else:
        storage.set_edge_property(("1", "2", "PARENT_OF"), key, value)

    with pytest.raises(ValueError):
        save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("kind", ["node", "edge"])
def test_save_tsv_value_not_json_serializable_raises_type_error(
    tmp_path: Path, kind: str
) -> None:
    storage = _sample()
    if kind == "node":
        storage.set_node_property("3", "bad", object())
    else:
        storage.set_edge_property(("2", "3", "FLOWS_TO"), "bad", object())

    with pytest.raises(TypeError):
        save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    assert list(tmp_path.iterdir()) == []


def test_save_tsv_unwritable_path_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        save_tsv(_sample(), tmp_path / "absent" / "n.csv", tmp_path / "e.csv")


# load_storage


def _tiny_fg(data_dir: Path) -> Path:
    return data_dir / "tiny-fg.bin"


def _snapshot(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return a copy of every node and edge of a storage with its
    properties, which a later change of the storage leaves as it is."""
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
    return copy.deepcopy((nodes, edges))


@pytest.mark.parametrize("fmt", [None, "flatgraph", GraphFormat.FLATGRAPH])
def test_load_storage_flatgraph_reads_base_layer(
    data_dir: Path, fmt: GraphFormat | str | None
) -> None:
    path = _tiny_fg(data_dir)
    expected = Storage(read_graph(path, GraphFormat.FLATGRAPH, JoernSchema.bundled()))

    loaded = load_storage(str(path), fmt)

    assert isinstance(loaded, Storage)
    assert loaded.node_count() == 193
    assert _snapshot(loaded) == _snapshot(expected)


@pytest.mark.parametrize("fmt", [None, "json", GraphFormat.JSON])
@pytest.mark.parametrize(
    "as_type",
    [
        Path,  # path object
        str,  # path text
    ],
)
def test_load_storage_json_reads_graph(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    as_type: Callable[[Path], Any],
    fmt: GraphFormat | str | None,
) -> None:
    directory = _case(data_dir, "load_storage_json_populates")

    loaded = load_storage(as_type(directory / "graph.json"), fmt)

    assert isinstance(loaded, Storage)
    assert graph_snapshot(loaded) == _expected(directory)["graph"]


def test_load_storage_json_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        load_storage(tmp_path / "absent.json", "json")


@pytest.mark.parametrize("fmt", [None, "phpjoern-csv", GraphFormat.PHPJOERN_CSV])
def test_load_storage_phpjoern_csv_matches_load_cpg_graph(
    data_dir: Path, tmp_path: Path, fmt: GraphFormat | str | None
) -> None:
    source = _case(data_dir, "load_cpg_graph_loads_csv", "basic_columns")
    shutil.copy(source / "nodes.csv", tmp_path / "nodes.csv")
    shutil.copy(source / "edges.csv", tmp_path / "rels.csv")

    loaded = load_storage(tmp_path, fmt)

    assert loaded.node_count() > 0
    assert _snapshot(loaded) == _snapshot(_load(source).storage)


def test_load_storage_passes_schema_to_reader(data_dir: Path) -> None:
    bundled = JoernSchema.bundled()
    without_reaching_def = JoernSchema(
        bundled.version,
        {label: bundled.properties(label) for label in bundled.node_labels},
        {
            etype: bundled.edge_property(etype)
            for etype in bundled.edge_types
            if etype != "REACHING_DEF"
        },
        {},
    )
    eid = ("30064771072", "124554051584", "REACHING_DEF", 0)

    default = load_storage(_tiny_fg(data_dir))
    given = load_storage(_tiny_fg(data_dir), schema=without_reaching_def)

    assert list(default.edge_properties(eid)) == ["VARIABLE"]
    assert list(given.edge_properties(eid)) == ["PROPERTY"]


@pytest.mark.parametrize(
    "name",
    [
        "no-such-format",  # never a format name
        "csv",  # names neither PHPJOERN_CSV nor NEO4J_CSV
    ],
)
def test_load_storage_unknown_format_name_raises_value_error(
    data_dir: Path, name: str
) -> None:
    with pytest.raises(ValueError):
        load_storage(_tiny_fg(data_dir), name)


def test_load_storage_undetectable_raises_format_error(tmp_path: Path) -> None:
    path = tmp_path / "plain.txt"
    path.write_text("not a graph", encoding="utf-8")

    with pytest.raises(FormatError):
        load_storage(path)


# save_flatgraph


@pytest.mark.parametrize("schema", [None, JoernSchema.bundled()])
def test_save_flatgraph_round_trip_keeps_storage(
    data_dir: Path, tmp_path: Path, schema: JoernSchema | None
) -> None:
    loaded = load_storage(_tiny_fg(data_dir))
    out = tmp_path / "cpg.bin"
    expected = _snapshot(loaded)

    changed = save_flatgraph(loaded, str(out), schema=schema)

    assert changed == {}
    assert _snapshot(loaded) == expected
    assert _snapshot(load_storage(out)) == expected


def test_save_flatgraph_positional_schema_raises_type_error(
    data_dir: Path, tmp_path: Path
) -> None:
    loaded = load_storage(_tiny_fg(data_dir))
    out = tmp_path / "cpg.bin"

    with pytest.raises(TypeError):
        save_flatgraph(loaded, out, JoernSchema.bundled())  # type: ignore[misc]

    assert not out.exists()


def test_save_flatgraph_new_node_returns_changed_identifier(
    data_dir: Path, tmp_path: Path
) -> None:
    loaded = load_storage(_tiny_fg(data_dir))
    loaded.add_node("new")
    loaded.set_node_property("new", "label", "FILE")

    changed = save_flatgraph(loaded, tmp_path / "cpg.bin")

    assert list(changed) == ["new"]
    again = load_storage(tmp_path / "cpg.bin")
    assert again.node_property(changed["new"], "label") == "FILE"


def test_save_flatgraph_schema_problem_raises_before_writing(
    data_dir: Path, tmp_path: Path
) -> None:
    loaded = load_storage(_tiny_fg(data_dir))
    loaded.add_node("unlabelled")
    out = tmp_path / "cpg.bin"

    with pytest.raises(SchemaError) as caught:
        save_flatgraph(loaded, out)

    assert any("unlabelled" in p for p in caught.value.problems)
    assert not out.exists()


@pytest.mark.xfail(
    strict=True,
    reason="load_storage passes an export folder, not its export file, "
    "to the GraphML and GraphSON readers and raises IsADirectoryError",
)
@pytest.mark.parametrize("folder", ["graphml", "graphson"])
def test_load_storage_export_folder_reads_its_export_file(
    data_dir: Path, folder: str
) -> None:
    loaded = load_storage(data_dir / "tiny-exp" / folder)

    assert loaded.node_count() == 193
    assert loaded.edge_count() == 910


@pytest.mark.xfail(
    strict=True,
    reason="the phpjoern CSV reader keeps the field size limit of the csv "
    "module, 131072 characters, and raises csv.Error for a longer cell",
)
def test_save_tsv_cell_of_131073_characters_reads_back_unchanged(
    tmp_path: Path,
) -> None:
    text = "a" * 131073
    storage = Storage()
    storage.add_node("1")
    storage.set_node_property("1", "code", text)
    nodes, edges = tmp_path / "n.csv", tmp_path / "e.csv"

    save_tsv(storage, nodes, edges)
    loaded = load_cpg_graph(nodes, edges)

    assert loaded.storage.node_property("1", "code") == text


@pytest.mark.xfail(
    strict=True,
    reason="save_tsv raises the ValueError of json.dumps for a value that holds itself",
)
def test_save_tsv_value_holding_itself_raises_type_error(tmp_path: Path) -> None:
    value: list[Any] = []
    value.append(value)
    storage = _sample()
    storage.set_node_property("3", "bad", value)

    with pytest.raises(TypeError):
        save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    assert list(tmp_path.iterdir()) == []
