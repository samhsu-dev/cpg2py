"""Tests of the graph loaders (cpg2py._loaders).

test_storage_from_json_populates_storage_from_path_or_str:
    storage_from_json accepts a Path or a str and loads the graph.
test_storage_from_json_missing_file_raises_os_error:
    An absent file raises OSError.
test_cpg_graph_loads_csv_builds_nodes_and_edges:
    Each CSV column becomes a property of its node or edge.
test_cpg_graph_loads_csv_returns_cpg_graph:
    The result is a CpgGraph over a new storage.
test_cpg_graph_skips_rows_without_id_node_is_not_added:
    A node row without an identifier adds no node.
test_cpg_graph_warns_when_verbose_logs_each_anomaly:
    verbose=True logs a warning per duplicate or missing node.
test_cpg_graph_warns_when_quiet_logs_nothing:
    verbose=False builds the same graph and logs nothing.
test_cpg_graph_missing_file_raises_os_error:
    An absent node file or edge file raises OSError.
test_cpg_graph_typed_edge_columns_reads_endpoints:
    start, end and type name the edge, each by its plain header or
    else by its :str header; with both, the plain header wins.
test_cpg_graph_key_column_sets_edge_key:
    A key:int cell sets the edge key and is no property; empty is 0.
test_cpg_graph_key_column_not_integer_raises_value_error:
    A key:int cell that is not an integer raises ValueError.
test_save_tsv_round_trip_keeps_graph_as_text:
    cpg_graph reads back the nodes, edges and keys; values as text.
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
test_storage_from_file_flatgraph_reads_base_layer:
    The flatgraph sample, by detection, format name or GraphFormat,
    becomes a new Storage with the nodes and edges of read_graph.
test_storage_from_file_json_goes_through_storage_from_json:
    A JSON file, detected or named, loads as storage_from_json loads it.
test_storage_from_file_phpjoern_csv_reads_pair_as_cpg_graph:
    A folder with nodes.csv and rels.csv, detected or named, loads as
    cpg_graph loads the pair.
test_storage_from_file_passes_schema_to_reader:
    The schema argument, not the bundled schema, names the edge
    property of the reader.
test_storage_from_file_unknown_format_name_raises_value_error:
    A format name no GraphFormat has raises ValueError.
test_storage_from_file_undetectable_raises_format_error:
    A file that matches no format raises FormatError.
test_save_flatgraph_round_trip_keeps_storage:
    save_flatgraph of a read flatgraph, with the bundled or a given
    schema, writes a file that reads back with the same nodes, edges
    and properties, and returns an empty map.
test_save_flatgraph_new_node_returns_changed_identifier:
    A node added under an identifier of no position appears in the
    returned map.
test_save_flatgraph_schema_problem_raises_before_writing:
    A storage that fails the schema check raises SchemaError and
    leaves the path absent.
"""

from __future__ import annotations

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
    cpg_graph,
    save_flatgraph,
    save_tsv,
    storage_from_file,
    storage_from_json,
)
from cpg2py._abc import Storage
from cpg2py._formats import read_graph


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _expected(directory: Path) -> Any:
    return json.loads((directory / "expected.json").read_text(encoding="utf-8"))


def _load(directory: Path, verbose: bool = False) -> CpgGraph:
    return cpg_graph(directory / "nodes.csv", directory / "edges.csv", verbose=verbose)


def _edge_ids(target: Storage) -> list[list[str | int]]:
    return [list(eid) for eid in sorted(target.get_edges())]


# storage_from_json


@pytest.mark.parametrize(
    "as_type",
    [
        Path,  # path object
        str,  # path text
    ],
)
def test_storage_from_json_populates_storage_from_path_or_str(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    as_type: Callable[[Path], Any],
) -> None:
    directory = _case(data_dir, "storage_from_json_populates")

    loaded = storage_from_json(as_type(directory / "graph.json"))

    assert isinstance(loaded, Storage)
    assert graph_snapshot(loaded) == _expected(directory)["graph"]


def test_storage_from_json_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        storage_from_json(tmp_path / "absent.json")


# cpg_graph: loading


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
def test_cpg_graph_loads_csv_builds_nodes_and_edges(
    data_dir: Path,
    graph_snapshot: Callable[[Storage], dict[str, Any]],
    case: str,
) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", case)

    graph = _load(directory)

    assert graph_snapshot(graph.storage) == _expected(directory)


def test_cpg_graph_loads_csv_returns_cpg_graph(data_dir: Path) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", "basic_columns")

    graph = _load(directory)

    assert isinstance(graph, CpgGraph)
    assert graph.node("1").name == "node1"
    assert graph.edge("1", "2", "PARENT_OF").var == "x"


@pytest.mark.parametrize(
    "case",
    [
        "short_row",  # row with fewer cells than the header
        "no_id_column",  # neither id:int nor id in the header
    ],
)
def test_cpg_graph_skips_rows_without_id_node_is_not_added(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_skips_rows_without_id", case)

    graph = _load(directory)

    assert sorted(graph.storage.get_nodes()) == _expected(directory)["nodes"]


# cpg_graph: warnings


@pytest.mark.parametrize(
    "case",
    [
        "duplicate_node",  # node identifier repeated
        "duplicate_edge",  # edge row repeated
        "missing_start_node",  # edge start has no node row
        "missing_end_node",  # edge end has no node row
    ],
)
def test_cpg_graph_warns_when_verbose_logs_each_anomaly(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_warns_when_verbose", case)
    expected = _expected(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory, verbose=True)

    assert sorted(graph.storage.get_nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]
    assert [r.levelno for r in caplog.records] == [logging.WARNING] * len(
        expected["warning_mentions"]
    )
    for record, mentions in zip(caplog.records, expected["warning_mentions"]):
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
def test_cpg_graph_warns_when_quiet_logs_nothing(
    data_dir: Path, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_warns_when_verbose", case)
    expected = _expected(directory)

    with caplog.at_level(logging.WARNING, logger="cpg2py"):
        graph = _load(directory)

    assert caplog.records == []
    assert sorted(graph.storage.get_nodes()) == expected["nodes"]
    assert _edge_ids(graph.storage) == expected["edges"]


# cpg_graph: errors


@pytest.mark.parametrize(
    "missing",
    [
        "nodes.csv",  # node file absent
        "edges.csv",  # edge file absent
    ],
)
def test_cpg_graph_missing_file_raises_os_error(
    data_dir: Path, tmp_path: Path, missing: str
) -> None:
    directory = _case(data_dir, "cpg_graph_loads_csv", "basic_columns")
    files = {"nodes.csv": directory / "nodes.csv", "edges.csv": directory / "edges.csv"}
    files[missing] = tmp_path / "absent.csv"

    with pytest.raises(OSError):
        cpg_graph(files["nodes.csv"], files["edges.csv"])


# cpg_graph: edge columns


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
def test_cpg_graph_typed_edge_columns_reads_endpoints(
    data_dir: Path, case: str
) -> None:
    directory = _case(data_dir, "cpg_graph_typed_edge_columns", case)

    graph = _load(directory)

    assert _edge_ids(graph.storage) == _expected(directory)["edges"]


# cpg_graph: edge key column


def _write_pair(tmp_path: Path, nodes: str, edges: str) -> tuple[Path, Path]:
    node_csv, edge_csv = tmp_path / "nodes.csv", tmp_path / "edges.csv"
    node_csv.write_text(nodes, encoding="utf-8")
    edge_csv.write_text(edges, encoding="utf-8")
    return node_csv, edge_csv


def test_cpg_graph_key_column_sets_edge_key(tmp_path: Path) -> None:
    pair = _write_pair(
        tmp_path,
        "id:int\n1\n2\n",
        "start\tend\ttype\tkey:int\n1\t2\tR\t0\n1\t2\tR\t3\n1\t2\tS\t\n",
    )

    storage = cpg_graph(*pair).storage

    assert _edge_ids(storage) == [
        ["1", "2", "R", 0],
        ["1", "2", "R", 3],
        ["1", "2", "S", 0],
    ]
    assert storage.get_edge_props(("1", "2", "R", 3)) == {
        "start": "1",
        "end": "2",
        "type": "R",
    }


def test_cpg_graph_key_column_not_integer_raises_value_error(tmp_path: Path) -> None:
    pair = _write_pair(
        tmp_path, "id:int\n1\n", "start\tend\ttype\tkey:int\n1\t1\tR\tx\n"
    )

    with pytest.raises(ValueError):
        cpg_graph(*pair)


# save_tsv


def _sample() -> Storage:
    storage = Storage()
    storage.add_node("1")
    storage.add_node("2")
    storage.add_node("3")
    storage.set_node_props("1", {"id:int": "1", "name": "main", "line": 7})
    storage.set_node_props("2", {"name": 'a\tb\nc "q" \r', "flags": ["x", "y"]})
    storage.set_node_props("3", {"done": True, "none": None})
    storage.add_edge(("1", "2", "PARENT_OF"))
    storage.set_edge_props(("1", "2", "PARENT_OF"), {"type": "PARENT_OF", "var": "v"})
    storage.new_edge("1", "2", "PARENT_OF")
    storage.add_edge(("2", "3", "FLOWS_TO"))
    return storage


def test_save_tsv_round_trip_keeps_graph_as_text(tmp_path: Path) -> None:
    source = _sample()

    save_tsv(source, tmp_path / "n.csv", str(tmp_path / "e.csv"))
    back = cpg_graph(tmp_path / "n.csv", tmp_path / "e.csv").storage

    assert list(back.get_nodes()) == ["1", "2", "3"]
    assert list(back.get_edges()) == list(source.get_edges())
    assert back.get_node_props("1") == {
        "id:int": "1",
        "name": "main",
        "line": "7",
        "flags": "",
        "done": "",
        "none": "",
    }
    assert back.get_node_props("2") == {
        "id:int": "2",
        "name": 'a\tb\nc "q" \r',
        "line": "",
        "flags": '["x", "y"]',
        "done": "",
        "none": "",
    }
    assert back.get_node_prop("3", "done") == "True"
    assert back.get_node_prop("3", "none") == ""
    assert back.get_edge_props(("1", "2", "PARENT_OF", 1)) == {
        "start": "1",
        "end": "2",
        "type": "PARENT_OF",
        "var": "",
    }
    assert back.get_edge_prop(("1", "2", "PARENT_OF", 0), "var") == "v"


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
    storage.set_edge_prop(("2", "3", "FLOWS_TO"), "key:int", 0)

    save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    back = cpg_graph(tmp_path / "n.csv", tmp_path / "e.csv").storage

    edge_header = (tmp_path / "e.csv").read_text(encoding="utf-8").split("\n")[0]
    assert edge_header == "start\tend\ttype\tkey:int\tvar"
    assert list(back.get_edges()) == list(storage.get_edges())
    assert "key:int" not in (back.get_edge_props(("2", "3", "FLOWS_TO")) or {})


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
        storage.set_node_prop("1", key, value)
    else:
        storage.set_edge_prop(("1", "2", "PARENT_OF"), key, value)

    with pytest.raises(ValueError):
        save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("kind", ["node", "edge"])
def test_save_tsv_value_not_json_serializable_raises_type_error(
    tmp_path: Path, kind: str
) -> None:
    storage = _sample()
    if kind == "node":
        storage.set_node_prop("3", "bad", object())
    else:
        storage.set_edge_prop(("2", "3", "FLOWS_TO"), "bad", object())

    with pytest.raises(TypeError):
        save_tsv(storage, tmp_path / "n.csv", tmp_path / "e.csv")
    assert list(tmp_path.iterdir()) == []


def test_save_tsv_unwritable_path_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        save_tsv(_sample(), tmp_path / "absent" / "n.csv", tmp_path / "e.csv")


# storage_from_file


def _tiny_fg(data_dir: Path) -> Path:
    return data_dir / "tiny-fg.bin"


def _snapshot(target: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return every node and edge of a storage with its properties."""
    nodes = {nid: target.get_node_props(nid) for nid in target.get_nodes()}
    edges = {eid: target.get_edge_props(eid) for eid in target.get_edges()}
    return nodes, edges


@pytest.mark.parametrize("fmt", [None, "flatgraph", GraphFormat.FLATGRAPH])
def test_storage_from_file_flatgraph_reads_base_layer(
    data_dir: Path, fmt: GraphFormat | str | None
) -> None:
    path = _tiny_fg(data_dir)
    expected = Storage(read_graph(path, GraphFormat.FLATGRAPH, JoernSchema.bundled()))

    loaded = storage_from_file(str(path), fmt)

    assert isinstance(loaded, Storage)
    assert loaded.node_count() == 193
    assert _snapshot(loaded) == _snapshot(expected)


@pytest.mark.parametrize("fmt", [None, "json", GraphFormat.JSON])
def test_storage_from_file_json_goes_through_storage_from_json(
    data_dir: Path, fmt: GraphFormat | str | None
) -> None:
    path = _case(data_dir, "storage_from_json_populates") / "graph.json"

    loaded = storage_from_file(path, fmt)

    assert _snapshot(loaded) == _snapshot(storage_from_json(path))


@pytest.mark.parametrize("fmt", [None, "csv", GraphFormat.PHPJOERN_CSV])
def test_storage_from_file_phpjoern_csv_reads_pair_as_cpg_graph(
    data_dir: Path, tmp_path: Path, fmt: GraphFormat | str | None
) -> None:
    source = _case(data_dir, "cpg_graph_loads_csv", "basic_columns")
    shutil.copy(source / "nodes.csv", tmp_path / "nodes.csv")
    shutil.copy(source / "edges.csv", tmp_path / "rels.csv")

    loaded = storage_from_file(tmp_path, fmt)

    assert loaded.node_count() > 0
    assert _snapshot(loaded) == _snapshot(_load(source).storage)


def test_storage_from_file_passes_schema_to_reader(data_dir: Path) -> None:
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

    default = storage_from_file(_tiny_fg(data_dir))
    given = storage_from_file(_tiny_fg(data_dir), schema=without_reaching_def)

    assert list(default.get_edge_props(eid) or {}) == ["VARIABLE"]
    assert list(given.get_edge_props(eid) or {}) == ["PROPERTY"]


def test_storage_from_file_unknown_format_name_raises_value_error(
    data_dir: Path,
) -> None:
    with pytest.raises(ValueError):
        storage_from_file(_tiny_fg(data_dir), "no-such-format")


def test_storage_from_file_undetectable_raises_format_error(tmp_path: Path) -> None:
    path = tmp_path / "plain.txt"
    path.write_text("not a graph", encoding="utf-8")

    with pytest.raises(FormatError):
        storage_from_file(path)


# save_flatgraph


@pytest.mark.parametrize("schema", [None, JoernSchema.bundled()])
def test_save_flatgraph_round_trip_keeps_storage(
    data_dir: Path, tmp_path: Path, schema: JoernSchema | None
) -> None:
    loaded = storage_from_file(_tiny_fg(data_dir))
    out = tmp_path / "cpg.bin"

    changed = save_flatgraph(loaded, str(out), schema)

    assert changed == {}
    assert _snapshot(storage_from_file(out)) == _snapshot(loaded)


def test_save_flatgraph_new_node_returns_changed_identifier(
    data_dir: Path, tmp_path: Path
) -> None:
    loaded = storage_from_file(_tiny_fg(data_dir))
    loaded.add_node("new")
    loaded.set_node_prop("new", "label", "FILE")

    changed = save_flatgraph(loaded, tmp_path / "cpg.bin")

    assert list(changed) == ["new"]
    again = storage_from_file(tmp_path / "cpg.bin")
    assert again.get_node_prop(changed["new"], "label") == "FILE"


def test_save_flatgraph_schema_problem_raises_before_writing(
    data_dir: Path, tmp_path: Path
) -> None:
    loaded = storage_from_file(_tiny_fg(data_dir))
    loaded.add_node("unlabelled")
    out = tmp_path / "cpg.bin"

    with pytest.raises(SchemaError) as caught:
        save_flatgraph(loaded, out)

    assert any("unlabelled" in p for p in caught.value.problems)
    assert not out.exists()
