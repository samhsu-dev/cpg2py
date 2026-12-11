"""Tests of CpgGraph (cpg2py._cpg.graph).

test_cpg_graph_class_is_abc_graph_querier_of_cpg_types:
    CpgGraph subclasses AbcGraphQuerier[CpgNode, CpgEdge].
test_cpg_graph_query_methods_return_concrete_types:
    Query methods return CpgNode and CpgEdge instances.
test_cpg_graph_node_existing_id_returns_cpg_node:
    node returns a CpgNode of the stored identifier.
test_cpg_graph_node_missing_id_raises_node_not_found:
    node raises NodeNotFoundError for an absent identifier.
test_cpg_graph_node_storage_failure_raises_node_not_found_with_cause:
    Another failure is logged and re-raised as NodeNotFoundError.
test_cpg_graph_edge_existing_id_returns_cpg_edge:
    edge returns a CpgEdge with the given identifier.
test_cpg_graph_edge_missing_id_raises_edge_not_found:
    edge raises EdgeNotFoundError for an absent edge.
test_cpg_graph_edge_storage_failure_raises_edge_not_found_with_cause:
    Another failure is logged and re-raised as EdgeNotFoundError.
test_cpg_graph_nodes_empty_storage_returns_nothing:
    An empty graph has no node and no edge.
test_cpg_graph_first_node_empty_storage_returns_none:
    first_node of an empty graph is None.
test_cpg_graph_children_follows_parent_of_edges:
    children follows the PARENT_OF edges away from the node.
test_cpg_graph_parent_follows_parent_of_edges:
    parent follows the PARENT_OF edges toward the node.
test_cpg_graph_flow_to_follows_flows_to_edges:
    flow_to follows the FLOWS_TO edges away from the node.
test_cpg_graph_flow_from_follows_flows_to_edges:
    flow_from follows the FLOWS_TO edges toward the node.
test_cpg_graph_relation_extra_condition_filters_edges:
    The extra condition narrows the edges a relation follows.
test_cpg_graph_relation_filters_on_type_property_not_edge_type:
    Relations read the "type" property, not the edge type.
test_cpg_graph_relation_edge_without_type_property_is_skipped:
    An edge with no type property is never followed.
test_cpg_graph_topfile_node_file_node_returns_itself:
    A node of type File is its own top file node.
test_cpg_graph_topfile_node_toplevel_flag_returns_itself:
    A node with the flag TOPLEVEL_FILE is its own top file node.
test_cpg_graph_topfile_node_follows_ancestor_edges:
    The search goes up PARENT_OF, ENTRY and EXIT edges.
test_cpg_graph_topfile_node_skips_dead_end_predecessor:
    A predecessor without a file does not stop the search.
test_cpg_graph_topfile_node_returns_first_in_incidence_order:
    With two files above, the first predecessor wins.
test_cpg_graph_topfile_node_other_edge_type_is_not_followed:
    An edge of another type does not lead to a file.
test_cpg_graph_topfile_node_without_file_raises_and_logs_error:
    No file above raises TopFileNotFoundError, logged at ERROR.
test_cpg_graph_topfile_node_missing_node_raises_node_not_found:
    An absent start node raises NodeNotFoundError.
test_cpg_graph_topfile_node_result_survives_storage_change:
    The cached result stays after the storage changes.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any, Callable
from unittest.mock import create_autospec

import pytest

from cpg2py import (
    AbcGraphQuerier,
    EdgeNotFoundError,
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
        storage.add_edge((source, target, edge_type))
        storage.set_edge_props((source, target, edge_type), {"type": edge_type})

    return add


@pytest.fixture(autouse=True)
def cleared_topfile_cache() -> Iterator[None]:
    """Release the graphs that the topfile_node cache keeps alive."""
    yield
    CpgGraph.topfile_node.cache_clear()


def _ids(nodes: Any) -> list[str]:
    return [n.id for n in nodes]


# Construction


def test_cpg_graph_class_is_abc_graph_querier_of_cpg_types(
    storage: Storage,
) -> None:
    graph = CpgGraph(storage)

    assert isinstance(graph, AbcGraphQuerier)
    assert AbcGraphQuerier[CpgNode, CpgEdge] in vars(CpgGraph)["__orig_bases__"]


def test_cpg_graph_query_methods_return_concrete_types(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")
    node = graph.node("1")

    assert isinstance(node, CpgNode)
    assert isinstance(graph.edge("1", "2", "PARENT_OF"), CpgEdge)
    assert all(isinstance(n, CpgNode) for n in graph.nodes())
    assert all(isinstance(e, CpgEdge) for e in graph.edges())
    assert all(isinstance(n, CpgNode) for n in graph.succ(node))
    assert all(isinstance(n, CpgNode) for n in graph.descendants(node))
    assert all(isinstance(n, CpgNode) for n in graph.ancestors(graph.node("2")))
    assert isinstance(graph.first_node(), CpgNode)


def test_cpg_graph_node_existing_id_returns_cpg_node(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("n1")

    node = graph.node("n1")

    assert isinstance(node, CpgNode)
    assert node.id == "n1"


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


def test_cpg_graph_node_storage_failure_raises_node_not_found_with_cause(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # A real Storage cannot fail here: contains_node and contains_edge
    # look up str keys in a dict, so only a stand-in raises.
    broken = create_autospec(Storage, instance=True)
    broken.contains_node.side_effect = RuntimeError("storage failed")

    at_error = caplog.at_level(logging.ERROR, logger="cpg2py")
    with at_error, pytest.raises(NodeNotFoundError) as excinfo:
        CpgGraph(broken).node("n1")

    assert excinfo.value.node_id == "n1"
    assert isinstance(excinfo.value.__cause__, RuntimeError)
    assert [r.levelno for r in caplog.records] == [logging.ERROR]
    assert "n1" in caplog.records[0].getMessage()
    broken.contains_node.assert_called_once_with("n1")


def test_cpg_graph_edge_existing_id_returns_cpg_edge(
    graph: CpgGraph, add_edge: AddEdge
) -> None:
    add_edge("1", "2", "PARENT_OF")

    edge = graph.edge("1", "2", "PARENT_OF")

    assert isinstance(edge, CpgEdge)
    assert edge.id == ("1", "2", "PARENT_OF", 0)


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
    assert (error.from_id, error.to_id, error.edge_type) == components


def test_cpg_graph_edge_storage_failure_raises_edge_not_found_with_cause(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # A real Storage cannot fail here: contains_node and contains_edge
    # look up str keys in a dict, so only a stand-in raises.
    broken = create_autospec(Storage, instance=True)
    broken.contains_edge.side_effect = RuntimeError("storage failed")

    at_error = caplog.at_level(logging.ERROR, logger="cpg2py")
    with at_error, pytest.raises(EdgeNotFoundError) as excinfo:
        CpgGraph(broken).edge("1", "2", "T", 2)

    error = excinfo.value
    assert (error.from_id, error.to_id, error.edge_type, error.key) == (
        "1",
        "2",
        "T",
        2,
    )
    assert isinstance(error.__cause__, RuntimeError)
    assert [r.levelno for r in caplog.records] == [logging.ERROR]
    broken.contains_edge.assert_called_once_with(("1", "2", "T", 2))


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
        ("parent", "2", ["1"]),  # one parent
        ("parent", "1", []),  # no PARENT_OF edge into the node
        ("flow_to", "2", ["5"]),  # one flow successor
        ("flow_to", "1", []),  # no FLOWS_TO edge out of the node
        ("flow_from", "2", ["4"]),  # one flow predecessor
        ("flow_from", "1", []),  # no FLOWS_TO edge into the node
    ],
)
def test_cpg_graph_children_follows_parent_of_edges(
    graph: CpgGraph, relations: None, method: str, nid: str, expected: list[str]
) -> None:
    found = getattr(graph, method)(graph.node(nid))

    assert _ids(found) == expected


def test_cpg_graph_parent_follows_parent_of_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.parent(graph.node("3"))) == ["1"]


def test_cpg_graph_flow_to_follows_flows_to_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.flow_to(graph.node("4"))) == ["2"]


def test_cpg_graph_flow_from_follows_flows_to_edges(
    graph: CpgGraph, relations: None
) -> None:
    assert _ids(graph.flow_from(graph.node("5"))) == ["2"]


@pytest.mark.parametrize(
    "method,nid,expected",
    [
        ("children", "1", ["3"]),  # extra keeps one of two children
        ("parent", "2", []),  # extra rejects the only parent edge
        ("flow_to", "2", ["5"]),  # extra accepts the only flow edge
        ("flow_from", "2", []),  # extra rejects the only flow edge
    ],
)
def test_cpg_graph_relation_extra_condition_filters_edges(
    graph: CpgGraph, relations: None, method: str, nid: str, expected: list[str]
) -> None:
    def extra(edge: CpgEdge) -> bool:
        return edge.to_nid in ("3", "5")

    found = getattr(graph, method)(graph.node(nid), extra)

    assert _ids(found) == expected


def test_cpg_graph_relation_filters_on_type_property_not_edge_type(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge(("1", "2", "A"))
    storage.set_edge_props(("1", "2", "A"), {"type": "PARENT_OF"})

    assert _ids(graph.children(graph.node("1"))) == ["2"]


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
    storage.add_edge(("1", "2", "PARENT_OF"))
    storage.set_edge_props(("1", "2", "PARENT_OF"), props)

    assert _ids(graph.children(graph.node("1"))) == []


# Top file node


def test_cpg_graph_topfile_node_file_node_returns_itself(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("f")
    storage.set_node_props("f", {"type": "File"})

    assert graph.topfile_node("f").id == "f"


@pytest.mark.parametrize(
    "flags",
    [
        "TOPLEVEL_FILE",  # only flag
        "A TOPLEVEL_FILE B",  # flag among others
    ],
)
def test_cpg_graph_topfile_node_toplevel_flag_returns_itself(
    graph: CpgGraph, storage: Storage, flags: str
) -> None:
    storage.add_node("t")
    storage.set_node_props("t", {"flags": flags})

    assert graph.topfile_node("t").id == "t"


@pytest.mark.parametrize(
    "edge_type",
    [
        "PARENT_OF",  # syntax tree edge
        "ENTRY",  # function entry edge
        "EXIT",  # function exit edge
    ],
)
def test_cpg_graph_topfile_node_follows_ancestor_edges(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge, edge_type: str
) -> None:
    add_edge("file", "mid", "PARENT_OF")
    add_edge("mid", "leaf", edge_type)
    storage.set_node_props("file", {"type": "File"})

    assert graph.topfile_node("leaf").id == "file"


def test_cpg_graph_topfile_node_skips_dead_end_predecessor(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("dead", "leaf", "PARENT_OF")  # first in incidence order
    add_edge("file", "leaf", "PARENT_OF")
    storage.set_node_props("file", {"type": "File"})

    assert graph.topfile_node("leaf").id == "file"


def test_cpg_graph_topfile_node_returns_first_in_incidence_order(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("file_b", "leaf", "PARENT_OF")
    add_edge("file_a", "leaf", "PARENT_OF")
    storage.set_node_props("file_a", {"type": "File"})
    storage.set_node_props("file_b", {"type": "File"})

    assert graph.topfile_node("leaf").id == "file_b"


def test_cpg_graph_topfile_node_other_edge_type_is_not_followed(
    graph: CpgGraph, storage: Storage, add_edge: AddEdge
) -> None:
    add_edge("file", "leaf", "FLOWS_TO")
    storage.set_node_props("file", {"type": "File"})

    with pytest.raises(TopFileNotFoundError):
        graph.topfile_node("leaf")


def test_cpg_graph_topfile_node_without_file_raises_and_logs_error(
    graph: CpgGraph, storage: Storage, caplog: pytest.LogCaptureFixture
) -> None:
    storage.add_node("n1")
    storage.set_node_props("n1", {"type": "AST"})

    at_error = caplog.at_level(logging.ERROR, logger="cpg2py")
    with at_error, pytest.raises(TopFileNotFoundError) as excinfo:
        graph.topfile_node("n1")

    assert excinfo.value.node_id == "n1"
    assert [r.levelno for r in caplog.records] == [logging.ERROR]
    assert "n1" in caplog.records[0].getMessage()


def test_cpg_graph_topfile_node_missing_node_raises_node_not_found(
    graph: CpgGraph,
) -> None:
    with pytest.raises(NodeNotFoundError) as excinfo:
        graph.topfile_node("missing")

    assert excinfo.value.node_id == "missing"


def test_cpg_graph_topfile_node_result_survives_storage_change(
    graph: CpgGraph, storage: Storage
) -> None:
    storage.add_node("f")
    storage.set_node_props("f", {"type": "File"})
    assert graph.topfile_node("f").id == "f"

    storage.set_node_props("f", {"type": "AST"})

    assert graph.topfile_node("f").id == "f"
