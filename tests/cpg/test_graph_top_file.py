"""Tests of the top file search of CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_top_file_node_file_node_returns_itself:
    A node of type File is its own top file node.
test_cpg_graph_top_file_node_toplevel_flag_returns_itself:
    A node with the flag TOPLEVEL_FILE is its own top file node.
test_cpg_graph_top_file_node_follows_ancestor_edges:
    The search goes up PARENT_OF, ENTRY and EXIT edges.
test_cpg_graph_top_file_node_skips_dead_end_predecessor:
    A predecessor without a file does not stop the search.
test_cpg_graph_top_file_node_returns_first_in_incidence_order:
    With two files above, the first predecessor wins.
test_cpg_graph_top_file_node_searches_depth_first:
    A file far above the first predecessor wins over a file that is
    the second predecessor.
test_cpg_graph_top_file_node_other_edge_type_is_not_followed:
    An edge of another type does not lead to a file.
test_cpg_graph_top_file_node_without_file_raises_and_logs_nothing:
    No file above raises TopFileNotFoundError and writes no log
    record.
test_cpg_graph_top_file_node_cycle_without_file_raises:
    A cycle of PARENT_OF edges with no file ends in
    TopFileNotFoundError.
test_cpg_graph_top_file_node_removed_node_raises_node_not_found:
    A start node removed from the storage raises NodeNotFoundError.
test_cpg_graph_top_file_node_follows_storage_change:
    A call after a storage change gives the result of the changed
    storage.
test_cpg_graph_top_file_node_of_another_storage_raises_value_error:
    A node querier of another storage raises ValueError, also when it
    is a file node and when both storages hold its node identifier.
test_cpg_graph_top_file_node_reads_node_querier_of_another_class:
    A node querier of another class on the same storage is read by its
    node identifier.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

import pytest

from cpg2py import NodeNotFoundError, TopFileNotFoundError
from cpg2py._abc import Storage
from cpg2py._cpg import CpgGraph
from cpg2py._joern import JoernNode

AddEdge = Callable[[str, str, str], None]


# Top file node


def test_cpg_graph_top_file_node_file_node_returns_itself(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("f")
    storage.set_node_properties("f", {"type": "File"})

    assert graph.top_file_node(graph.node("f")).node_id == "f"


@pytest.mark.parametrize(
    "flags",
    [
        "TOPLEVEL_FILE",  # only flag
        "A TOPLEVEL_FILE B",  # flag among others
    ],
)
def test_cpg_graph_top_file_node_toplevel_flag_returns_itself(
    graph: CpgGraph, storage: Storage, flags: str
) -> None:
    storage.add_node("t")
    storage.set_node_properties("t", {"flags": flags})

    assert graph.top_file_node(graph.node("t")).node_id == "t"


@pytest.mark.parametrize(
    "edge_type",
    [
        "PARENT_OF",  # syntax tree edge
        "ENTRY",  # function entry edge
        "EXIT",  # function exit edge
    ],
)
def test_cpg_graph_top_file_node_follows_ancestor_edges(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge, edge_type: str
) -> None:
    add_edge("file", "mid", "PARENT_OF")
    add_edge("mid", "leaf", edge_type)
    storage.set_node_properties("file", {"type": "File"})

    assert graph.top_file_node(graph.node("leaf")).node_id == "file"


def test_cpg_graph_top_file_node_skips_dead_end_predecessor(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("dead", "leaf", "PARENT_OF")  # first in incidence order
    add_edge("file", "leaf", "PARENT_OF")
    storage.set_node_properties("file", {"type": "File"})

    assert graph.top_file_node(graph.node("leaf")).node_id == "file"


def test_cpg_graph_top_file_node_returns_first_in_incidence_order(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("file_b", "leaf", "PARENT_OF")
    add_edge("file_a", "leaf", "PARENT_OF")
    storage.set_node_properties("file_a", {"type": "File"})
    storage.set_node_properties("file_b", {"type": "File"})

    assert graph.top_file_node(graph.node("leaf")).node_id == "file_b"


def test_cpg_graph_top_file_node_searches_depth_first(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("mid", "leaf", "PARENT_OF")  # first in incidence order
    add_edge("near", "leaf", "PARENT_OF")
    add_edge("far", "mid", "PARENT_OF")
    storage.set_node_properties("near", {"type": "File"})
    storage.set_node_properties("far", {"type": "File"})

    assert graph.top_file_node(graph.node("leaf")).node_id == "far"


def test_cpg_graph_top_file_node_other_edge_type_is_not_followed(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("file", "leaf", "FLOWS_TO")
    storage.set_node_properties("file", {"type": "File"})

    with pytest.raises(TopFileNotFoundError) as excinfo:
        graph.top_file_node(graph.node("leaf"))

    assert excinfo.value.node_id == "leaf"


def test_cpg_graph_top_file_node_without_file_raises_and_logs_nothing(
    graph: CpgGraph, add_edge: AddEdge, caplog: pytest.LogCaptureFixture
) -> None:
    add_edge("n0", "n1", "PARENT_OF")

    at_debug = caplog.at_level(logging.DEBUG, logger="cpg2py")
    with at_debug, pytest.raises(TopFileNotFoundError) as excinfo:
        graph.top_file_node(graph.node("n1"))

    assert excinfo.value.node_id == "n1"
    assert caplog.records == []


def test_cpg_graph_top_file_node_cycle_without_file_raises(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("a", "b", "PARENT_OF")
    add_edge("b", "a", "PARENT_OF")

    with pytest.raises(TopFileNotFoundError) as excinfo:
        graph.top_file_node(graph.node("a"))

    assert excinfo.value.node_id == "a"


def test_cpg_graph_top_file_node_removed_node_raises_node_not_found(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("file", "leaf", "PARENT_OF")
    storage.set_node_properties("file", {"type": "File"})
    leaf = graph.node("leaf")
    storage.remove_node("leaf")

    with pytest.raises(NodeNotFoundError) as excinfo:
        graph.top_file_node(leaf)

    assert excinfo.value.node_id == "leaf"


def test_cpg_graph_top_file_node_follows_storage_change(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("old", "leaf", "PARENT_OF")
    storage.set_node_properties("old", {"type": "File"})
    leaf = graph.node("leaf")
    assert graph.top_file_node(leaf).node_id == "old"

    storage.set_node_properties("old", {"type": "AST"})
    add_edge("new", "old", "PARENT_OF")
    storage.set_node_properties("new", {"type": "File"})

    assert graph.top_file_node(leaf).node_id == "new"


@pytest.mark.parametrize(
    "held_by_both",
    [
        False,  # only the other storage holds the node identifier
        True,  # both storages hold the node identifier
    ],
)
def test_cpg_graph_top_file_node_of_another_storage_raises_value_error(
    graph: CpgGraph, storage: Storage, held_by_both: bool
) -> None:
    other = Storage()
    other.add_node("f")
    other.set_node_properties("f", {"type": "File"})
    if held_by_both:
        storage.add_node("f")
        storage.set_node_properties("f", {"type": "File"})

    with pytest.raises(ValueError) as excinfo:
        graph.top_file_node(CpgGraph(other).node("f"))

    assert excinfo.value.args[0] == "node 'f' is a node querier of another storage"


def test_cpg_graph_top_file_node_reads_node_querier_of_another_class(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    storage.add_node("f")
    storage.set_node_properties("f", {"type": "File"})
    storage.add_node("n")
    add_edge("f", "n", "PARENT_OF")

    top = graph.top_file_node(JoernNode(storage, "n"))  # type: ignore[arg-type]

    assert top.node_id == "f"
