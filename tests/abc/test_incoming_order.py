"""Tests of the supplied incoming order (cpg2py._abc._incoming_order),
through GraphBuilder.add_in_edges and GraphBuilder.freeze.

test_graph_builder_add_in_edges_orders_named_edges_first:
    The edges add_in_edges names come first in the named order; the
    other incoming edges follow in edge index order.
test_graph_builder_add_in_edges_calls_follow_call_order:
    Several calls for one node list their edges call after call.
test_graph_builder_add_in_edges_parallel_edges_in_edge_index_order:
    The k-th naming of a source takes its k-th edge of that edge type.
test_graph_builder_add_in_edges_unmatched_raises_value_error:
    Naming more edges from a source of an edge type than exist raises
    ValueError at freeze.
test_graph_builder_add_in_edges_several_calls_unmatched_raises_value_error:
    A naming without an edge in one of several calls for a node raises
    ValueError at freeze, which names its source and target.
test_graph_builder_add_in_edges_with_recorded_keys:
    With recorded edge keys, named parallel edges still follow edge
    index order.
test_graph_builder_add_in_edges_missing_node_raises_key_error:
    An unknown target or source raises KeyError and records nothing.
"""

from __future__ import annotations

import pytest

from cpg2py._abc.base import GraphBase, GraphBuilder


def _in_edges(base: GraphBase, node: int) -> list[tuple[int, str, int]]:
    """(source index, edge type, edge key) of each incoming edge."""
    return [
        (
            next(n for n in range(len(base.ids)) if base.out_off[n + 1] > e),
            base.types[base.out_typ[e]],
            base.out_key[e],
        )
        for e in base.in_edge[base.in_off[node] : base.in_off[node + 1]]
    ]


def _builder(nodes: int, edges: list[tuple[str, str, str]]) -> GraphBuilder:
    builder = GraphBuilder()
    for nid in range(nodes):
        builder.add_node(str(nid), {})
    for src, dst, etype in edges:
        builder.add_edge(src, dst, etype, {})
    return builder


def test_graph_builder_add_in_edges_orders_named_edges_first() -> None:
    builder = _builder(4, [("2", "3", "A"), ("0", "3", "B"), ("1", "3", "A")])
    builder.add_in_edges("3", "A", ["1", "2"])

    base = builder.freeze()

    assert _in_edges(base, 3) == [(1, "A", 0), (2, "A", 0), (0, "B", 0)]


def test_graph_builder_add_in_edges_calls_follow_call_order() -> None:
    builder = _builder(3, [("0", "2", "A"), ("1", "2", "B"), ("1", "2", "A")])
    builder.add_in_edges("2", "B", ["1"])
    builder.add_in_edges("2", "A", ["1", "0"])

    base = builder.freeze()

    assert _in_edges(base, 2) == [(1, "B", 0), (1, "A", 0), (0, "A", 0)]


def test_graph_builder_add_in_edges_parallel_edges_in_edge_index_order() -> None:
    builder = _builder(3, [("0", "1", "R"), ("2", "1", "R"), ("0", "1", "R")])
    builder.add_in_edges("1", "R", ["2", "0", "0"])

    base = builder.freeze()

    assert _in_edges(base, 1) == [(2, "R", 0), (0, "R", 0), (0, "R", 1)]


@pytest.mark.parametrize(
    "etype,srcs",
    [
        ("R", ["0", "0"]),  # one edge from 0, named twice
        ("S", ["0"]),  # no edge of the edge type
        ("R", ["1"]),  # no edge from the source
    ],
)
def test_graph_builder_add_in_edges_unmatched_raises_value_error(
    etype: str, srcs: list[str]
) -> None:
    builder = _builder(3, [("0", "2", "R"), ("1", "0", "R")])
    builder.add_in_edges("2", etype, srcs)

    with pytest.raises(ValueError) as excinfo:
        builder.freeze()

    assert "add_in_edges" in excinfo.value.args[0]


@pytest.mark.parametrize(
    ("calls", "named"),
    [
        # unmatched namings of two edge types in three calls
        ([("R", ["1"]), ("S", ["0"]), ("R", ["1"])], "'1' to '2'"),
        # a matched naming followed by an unmatched one
        ([("R", ["0"]), ("S", ["0"])], "'0' to '2'"),
    ],
)
def test_graph_builder_add_in_edges_several_calls_unmatched_raises_value_error(
    calls: list[tuple[str, list[str]]], named: str
) -> None:
    builder = _builder(3, [("0", "2", "R"), ("1", "0", "R")])
    for etype, srcs in calls:
        builder.add_in_edges("2", etype, srcs)

    with pytest.raises(ValueError, match="add_in_edges") as excinfo:
        builder.freeze()

    assert named in str(excinfo.value)


def test_graph_builder_add_in_edges_with_recorded_keys() -> None:
    builder = _builder(2, [])
    builder.add_edge("0", "1", "R", {}, key=1)
    builder.add_edge("0", "1", "R", {})
    builder.add_in_edges("1", "R", ["0", "0"])

    base = builder.freeze()

    assert _in_edges(base, 1) == [(0, "R", 1), (0, "R", 0)]


@pytest.mark.parametrize("dst,srcs", [("9", ["0"]), ("1", ["0", "9"])])
def test_graph_builder_add_in_edges_missing_node_raises_key_error(
    dst: str, srcs: list[str]
) -> None:
    builder = _builder(2, [("0", "1", "R")])

    with pytest.raises(KeyError) as excinfo:
        builder.add_in_edges(dst, "R", srcs)

    assert excinfo.value.args == ("9",)
    assert _in_edges(builder.freeze(), 1) == [(0, "R", 0)]
