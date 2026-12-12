"""Tests of flatgraph save of the graph loaders (cpg2py._loaders).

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
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from cpg2py import JoernSchema, SchemaError, load_storage, save_flatgraph
from cpg2py._abc import Storage


def _tiny_fg(data_dir: Path) -> Path:
    return data_dir / "tiny-fg.bin"


def _snapshot(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
    """Return a copy of every node and edge of a storage with its
    properties, which a later change of the storage leaves as it is."""
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
    return copy.deepcopy((nodes, edges))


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
