"""Tests of a Storage over a base layer (cpg2py._abc.storage).

test_storage_base_layer_reads_nodes_edges_and_props:
    A storage over a base layer reads its nodes, edges and properties.
test_storage_base_layer_elements_count_as_held:
    Base nodes and edges count as held for add and contains.
test_storage_base_layer_merges_added_elements_after_base:
    Added nodes and edges follow the base ones in every listing.
test_storage_base_layer_property_write_copies_on_write:
    A property write on a base element changes only that element.
test_storage_base_layer_remove_node_cascades_to_edges:
    Removing a base node removes its base edges from every listing.
test_storage_base_layer_remove_edge_keeps_parallel_edge:
    Removing a base edge keeps the parallel base edge and its key.
test_storage_loaded_file_readded_node_holds_only_new_edge:
    A node of a loaded file that is removed and added again has none
    of its base or added edges; an edge added then has edge key 0 and
    no properties.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import EdgeNotFoundError, NodeNotFoundError, load_storage
from cpg2py._abc import Storage


def test_storage_base_layer_reads_nodes_edges_and_props(
    based_storage: Storage,
) -> None:
    assert list(based_storage.nodes()) == ["1", "2", "3"]
    assert list(based_storage.edges()) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
        ("2", "3", "B", 0),
    ]
    assert based_storage.node_properties("1") == {"name": "a"}
    assert based_storage.node_properties("3") == {}
    assert based_storage.node_property("1", "name") == "a"
    assert based_storage.node_property("3", "name") is None
    assert based_storage.edge_property(("1", "2", "A", 1), "w") == 2
    assert based_storage.edge_property(("2", "3", "B"), "w") is None
    assert based_storage.edge_properties(("1", "2", "A")) == {"w": 1}
    assert list(based_storage.in_edges("2")) == [
        ("1", "2", "A", 0),
        ("1", "2", "A", 1),
    ]
    assert list(based_storage.predecessors("3")) == ["2"]
    assert repr(based_storage) == "Storage(nodes=3, edges=3)"


def test_storage_base_layer_elements_count_as_held(
    based_storage: Storage,
) -> None:
    assert based_storage.add_node("1") is False
    assert based_storage.add_edge("1", "2", "A", 1) == ("1", "2", "A", 1)
    assert based_storage.edge_count() == 3
    assert based_storage.edge_properties(("1", "2", "A", 1)) == {"w": 2}
    assert based_storage.contains_edge(("1", "2", "A", 2)) is False
    assert based_storage.contains_edge(("9", "2", "A")) is False


def test_storage_base_layer_merges_added_elements_after_base(
    based_storage: Storage,
) -> None:
    based_storage.add_node("4")
    based_storage.add_edge("1", "4", "C")
    based_storage.add_edge("4", "2", "C")

    assert list(based_storage.nodes()) == ["1", "2", "3", "4"]
    assert list(based_storage.out_edges("1"))[-1] == ("1", "4", "C", 0)
    assert list(based_storage.in_edges("2"))[-1] == ("4", "2", "C", 0)
    assert list(based_storage.edges())[-2:] == [
        ("1", "4", "C", 0),
        ("4", "2", "C", 0),
    ]
    assert based_storage.add_edge("1", "2", "A") == ("1", "2", "A", 2)


def test_storage_base_layer_property_write_copies_on_write(
    based_storage: Storage,
) -> None:
    based_storage.set_node_property("1", "line", 7)
    based_storage.set_edge_properties(("1", "2", "A", 1), {"w": 5})

    assert based_storage.node_properties("1") == {"name": "a", "line": 7}
    assert based_storage.node_property("1", "line") == 7
    assert based_storage.node_property("2", "line") is None
    assert based_storage.edge_properties(("1", "2", "A", 1)) == {"w": 5}
    assert based_storage.edge_property(("1", "2", "A", 1), "w") == 5
    assert based_storage.edge_property(("1", "2", "A", 0), "w") == 1


def test_storage_base_layer_remove_node_cascades_to_edges(
    based_storage: Storage,
) -> None:
    assert based_storage.remove_node("2") is True

    assert based_storage.contains_node("2") is False
    with pytest.raises(NodeNotFoundError) as excinfo:
        based_storage.node_properties("2")
    assert excinfo.value.node_id == "2"
    assert list(based_storage.edges()) == []
    assert list(based_storage.out_edges("1")) == []
    assert based_storage.node_count() == 2
    assert based_storage.edge_count() == 0
    assert based_storage.remove_node("2") is False
    assert based_storage.add_node("2") is True
    assert list(based_storage.in_edges("2")) == []


def test_storage_base_layer_remove_edge_keeps_parallel_edge(
    based_storage: Storage,
) -> None:
    assert based_storage.remove_edge(("1", "2", "A", 0)) is True

    assert based_storage.remove_edge(("1", "2", "A", 0)) is False
    assert list(based_storage.out_edges("1")) == [("1", "2", "A", 1)]
    assert based_storage.edge_count() == 2
    with pytest.raises(EdgeNotFoundError) as excinfo:
        based_storage.set_edge_property(("1", "2", "A", 0), "w", 9)
    assert excinfo.value.key == 0


def test_storage_loaded_file_readded_node_holds_only_new_edge(
    data_dir: Path,
) -> None:
    # The file holds the nodes 1 and 2 and the edge (1, 2, T, 0) with
    # the property k.
    storage = load_storage(data_dir / "load_storage_json_populates" / "graph.json")
    storage.set_edge_property(("1", "2", "T"), "k", "w")
    storage.add_edge("1", "2", "T")
    storage.add_edge("2", "1", "T")
    storage.add_edge("2", "2", "L")

    storage.remove_node("2")
    storage.add_node("2")
    added = storage.add_edge("1", "2", "T")

    assert added == ("1", "2", "T", 0)
    assert storage.edge_properties(added) == {}
    assert list(storage.edges()) == [added]
    assert list(storage.out_edges("1")) == [added]
    assert list(storage.in_edges("2")) == [added]
    assert list(storage.out_edges("2")) == []
    assert list(storage.in_edges("1")) == []
    assert storage.node_properties("2") == {}
