"""Tests of the TSV writer of the graph loaders (cpg2py._loaders).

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
test_save_tsv_cell_of_131073_characters_reads_back_unchanged:
    Disabled reproduction: a string value of 131073 characters that
    save_tsv wrote comes back from load_cpg_graph unchanged.
test_save_tsv_value_holding_itself_raises_type_error:
    Disabled reproduction: a list value that holds itself raises
    TypeError and writes no file.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from cpg2py import load_cpg_graph, save_tsv
from cpg2py._abc import Storage


def _case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
    """Return the data directory of a behaviour or one of its cases."""
    base = data_dir / behaviour
    return base if case is None else base / case


def _snapshot(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return a copy of every node and edge of a storage with its
    properties, which a later change of the storage leaves as it is."""
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
    return copy.deepcopy((nodes, edges))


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
