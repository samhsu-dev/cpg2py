"""Tests of CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_class_is_graph_querier_of_cpg_types:
    CpgGraph subclasses GraphQuerier[CpgNode, CpgEdge].
test_cpg_graph_query_methods_return_concrete_types:
    Query methods return CpgNode and CpgEdge instances.
test_cpg_graph_node_existing_id_returns_cpg_node:
    node returns a CpgNode of the stored identifier.
test_cpg_graph_node_missing_id_raises_node_not_found:
    node raises NodeNotFoundError for an absent identifier.
test_cpg_graph_node_storage_failure_propagates_unchanged:
    Another failure of the storage reaches the caller as raised.
test_cpg_graph_edge_existing_id_returns_cpg_edge:
    edge returns a CpgEdge with the given identifier.
test_cpg_graph_edge_missing_id_raises_edge_not_found:
    edge raises EdgeNotFoundError for an absent edge.
test_cpg_graph_edge_storage_failure_propagates_unchanged:
    Another failure of the storage reaches the caller as raised.
test_cpg_graph_nodes_empty_storage_returns_nothing:
    An empty graph has no node and no edge.
test_cpg_graph_first_node_empty_storage_returns_none:
    first_node of an empty graph is None.
test_cpg_graph_children_follows_parent_of_edges:
    children follows the PARENT_OF edges away from the node.
test_cpg_graph_parents_follows_parent_of_edges:
    parents follows the PARENT_OF edges toward the node.
test_cpg_graph_flows_to_follows_flows_to_edges:
    flows_to follows the FLOWS_TO edges away from the node.
test_cpg_graph_flows_from_follows_flows_to_edges:
    flows_from follows the FLOWS_TO edges toward the node.
test_cpg_graph_relation_parallel_edges_yield_node_per_edge:
    Two edges of one source, target and type give the related node
    twice.
test_cpg_graph_relation_where_condition_filters_edges:
    The where condition narrows the edges a relation follows.
test_cpg_graph_relation_filters_on_type_property_not_edge_type:
    Relations read the "type" property, not the edge type.
test_cpg_graph_relation_follows_edge_with_type_type_column:
    A relation follows an edge whose type is in the "type:TYPE" column.
test_cpg_graph_relation_removed_node_has_no_related_node:
    Each relation of a removed node yields nothing.
test_cpg_graph_relation_edge_without_type_property_is_skipped:
    An edge with no type property is never followed.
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
test_cpg_graph_top_file_node_without_file_raises_and_logs_error:
    No file above raises TopFileNotFoundError, logged once at ERROR.
test_cpg_graph_top_file_node_cycle_without_file_raises:
    A cycle of PARENT_OF edges with no file ends in
    TopFileNotFoundError.
test_cpg_graph_top_file_node_removed_node_raises_node_not_found:
    A start node removed from the storage raises NodeNotFoundError.
test_cpg_graph_top_file_node_follows_storage_change:
    A call after a storage change gives the result of the changed
    storage.
"""

from __future__ import annotations

import logging
from typing import Any, Callable
from unittest.mock import create_autospec

import pytest

from cpg2py import (
    EdgeNotFoundError,
    GraphQuerier,
    NodeNotFoundError,
    TopFileNotFoundError,
)
from cpg2py._abc import Storage
from cpg2py._cpg import CpgEdge, CpgGraph, CpgNode

AddEdge = Callable[[str, str, str], None]


@pytest.fixture
def add_edge(storage: Storage) -> AddEdge:
    """Return a function that adds nodes and a typed edge.

    The edge identifier carries the type, and the "type" property of
    the edge is set to the same value, as the CSV loader does.
    """

    def add(source: str, target: str, edge_type: str) -> None:
        for nid in (source, target):
            if not storage.contains_node(nid):
                storage.add_node(nid)
        edge_id = storage.add_edge(source, target, edge_type)
        storage.set_edge_properties(edge_id, {"type": edge_type})

    return add


def _ids(nodes: Any) -> list[str]:
    return [n.node_id for n in nodes]


# Construction


def test_cpg_graph_class_is_graph_querier_of_cpg_types(
    storage: Storage,
) -> None:
    graph = CpgGraph(storage)

    assert isinstance(graph, GraphQuerier)
    assert GraphQuerier[CpgNode, CpgEdge] in vars(CpgGraph)["__orig_bases__"]


def test_cpg_graph_query_methods_return_concrete_types(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")
    node = graph.node("1")

    assert isinstance(node, CpgNode)
    assert isinstance(graph.edge("1", "2", "PARENT_OF"), CpgEdge)
    assert all(isinstance(n, CpgNode) for n in graph.nodes())
    assert all(isinstance(e, CpgEdge) for e in graph.edges())
    assert all(isinstance(n, CpgNode) for n in graph.successors(node))
    assert all(isinstance(n, CpgNode) for n in graph.predecessors(graph.node("2")))
    assert all(isinstance(n, CpgNode) for n in graph.descendants(node))
    assert all(isinstance(n, CpgNode) for n in graph.ancestors(graph.node("2")))
    assert isinstance(graph.first_node(), CpgNode)


def test_cpg_graph_node_existing_id_returns_cpg_node(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("n1")

    node = graph.node("n1")

    assert isinstance(node, CpgNode)
    assert node.node_id == "n1"


@pytest.mark.parametrize(
    "node_id",
    [
        "missing",  # absent identifier
        "",  # empty identifier
    ],
)
def test_cpg_graph_node_missing_id_raises_node_not_found(
    graph: CpgGraph, node_id: str
) -> None:
    with pytest.raises(NodeNotFoundError) as excinfo:
        graph.node(node_id)

    assert excinfo.value.node_id == node_id


def test_cpg_graph_node_storage_failure_propagates_unchanged() -> None:
    # A real Storage cannot fail here: contains_node and contains_edge
    # look up str keys in a dict, so only a stand-in raises.
    broken = create_autospec(Storage, instance=True)
    broken.contains_node.side_effect = RuntimeError("storage failed")

    with pytest.raises(RuntimeError, match="storage failed"):
        CpgGraph(broken).node("n1")


def test_cpg_graph_edge_existing_id_returns_cpg_edge(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")

    edge = graph.edge("1", "2", "PARENT_OF")

    assert isinstance(edge, CpgEdge)
    assert edge.edge_id == ("1", "2", "PARENT_OF", 0)


@pytest.mark.parametrize(
    "components",
    [
        ("1", "2", "OTHER"),  # type differs
        ("2", "1", "T"),  # direction reversed
        ("9", "9", "T"),  # nodes absent
    ],
)
def test_cpg_graph_edge_missing_id_raises_edge_not_found(
    graph: CpgGraph, add_edge: AddEdge, components: tuple[str, str, str]
) -> None:
    add_edge("1", "2", "T")

    with pytest.raises(EdgeNotFoundError) as excinfo:
        graph.edge(*components)

    error = excinfo.value
    assert (error.source, error.target, error.edge_type) == components


def test_cpg_graph_edge_storage_failure_propagates_unchanged() -> None:
    # A real Storage cannot fail here: contains_node and contains_edge
    # look up str keys in a dict, so only a stand-in raises.
    broken = create_autospec(Storage, instance=True)
    broken.contains_edge.side_effect = RuntimeError("storage failed")

    with pytest.raises(RuntimeError, match="storage failed"):
        CpgGraph(broken).edge("1", "2", "T", 2)


def test_cpg_graph_nodes_empty_storage_returns_nothing(graph: CpgGraph) -> None:
    assert list(graph.nodes()) == []
    assert list(graph.edges()) == []


def test_cpg_graph_first_node_empty_storage_returns_none(
    graph: CpgGraph,
) -> None:
    assert graph.first_node() is None


# Typed relations


@pytest.fixture
def relations(add_edge: AddEdge) -> None:
    """PARENT_OF: 1->2, 1->3. FLOWS_TO: 4->2, 2->5."""
    add_edge("1", "2", "PARENT_OF")
    add_edge("1", "3", "PARENT_OF")
    add_edge("4", "2", "FLOWS_TO")
    add_edge("2", "5", "FLOWS_TO")


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["2", "3"]),  # two children
        ("children", "2", []),  # no PARENT_OF edge out of the node
        ("parents", "2", ["1"]),  # one parent
        ("parents", "1", []),  # no PARENT_OF edge into the node
        ("flows_to", "2", ["5"]),  # one flow successor
        ("flows_to", "1", []),  # no FLOWS_TO edge out of the node
        ("flows_from", "2", ["4"]),  # one flow predecessor
        ("flows_from", "1", []),  # no FLOWS_TO edge into the node
    ],
)
def test_cpg_graph_children_follows_parent_of_edges(
    graph: CpgGraph, relations: None, method: str, nid: str, expected: list[str]
) -> None:
    found = getattr(graph, method)(graph.node(nid))

    assert _ids(found) == expected


def test_cpg_graph_parents_follows_parent_of_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.parents(graph.node("3"))) == ["1"]


def test_cpg_graph_flows_to_follows_flows_to_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.flows_to(graph.node("4"))) == ["2"]


def test_cpg_graph_flows_from_follows_flows_to_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.flows_from(graph.node("5"))) == ["2"]


def test_cpg_graph_relation_parallel_edges_yield_node_per_edge(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")
    add_edge("1", "2", "PARENT_OF")

    assert _ids(graph.children(graph.node("1"))) == ["2", "2"]
    assert _ids(graph.parents(graph.node("2"))) == ["1", "1"]


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["3"]),  # where keeps one of two children
        ("parents", "2", []),  # where rejects the only parent edge
        ("flows_to", "2", ["5"]),  # where accepts the only flow edge
        ("flows_from", "2", []),  # where rejects the only flow edge
    ],
)
def test_cpg_graph_relation_where_condition_filters_edges(
    graph: CpgGraph, relations: None, method: str, nid: str, expected: list[str]
) -> None:
    def to_three_or_five(edge: CpgEdge) -> bool:
        return edge.target_id in ("3", "5")

    found = getattr(graph, method)(graph.node(nid), where=to_three_or_five)

    assert _ids(found) == expected


def test_cpg_graph_relation_filters_on_type_property_not_edge_type(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "A")
    storage.set_edge_properties(("1", "2", "A"), {"type": "PARENT_OF"})

    assert _ids(graph.children(graph.node("1"))) == ["2"]


def test_cpg_graph_relation_follows_edge_with_type_type_column(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "A")
    storage.set_edge_properties(("1", "2", "A"), {"type:TYPE": "FLOWS_TO"})

    assert _ids(graph.flows_to(graph.node("1"))) == ["2"]
    assert _ids(graph.flows_from(graph.node("2"))) == ["1"]


@pytest.mark.parametrize(
    "method,nid",
    [
        ("children", "1"),
        ("parents", "2"),
        ("flows_to", "2"),
        ("flows_from", "2"),
    ],
)
def test_cpg_graph_relation_removed_node_has_no_related_node(
    graph: CpgGraph, storage: Storage, relations: None, method: str, nid: str
) -> None:
    node = graph.node(nid)
    storage.remove_node(nid)

    assert _ids(getattr(graph, method)(node)) == []


@pytest.mark.parametrize(
    "props",
    [
        {},  # no property
        {"type": "FLOWS_TO"},  # another type
    ],
)
def test_cpg_graph_relation_edge_without_type_property_is_skipped(
    graph: CpgGraph, storage: Storage, props: dict[str, Any]
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "PARENT_OF")
    storage.set_edge_properties(("1", "2", "PARENT_OF"), props)

    assert _ids(graph.children(graph.node("1"))) == []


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

    with pytest.raises(TopFileNotFoundError):
        graph.top_file_node(graph.node("leaf"))


def test_cpg_graph_top_file_node_without_file_raises_and_logs_error(
    graph: CpgGraph, add_edge: AddEdge, caplog: pytest.LogCaptureFixture
) -> None:
    add_edge("n0", "n1", "PARENT_OF")

    at_error = caplog.at_level(logging.ERROR, logger="cpg2py")
    with at_error, pytest.raises(TopFileNotFoundError) as excinfo:
        graph.top_file_node(graph.node("n1"))

    assert excinfo.value.node_id == "n1"
    assert [r.levelno for r in caplog.records] == [logging.ERROR]
    assert "n1" in caplog.records[0].getMessage()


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
