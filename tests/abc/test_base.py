"""Tests of the base layer builder (cpg2py._abc.base).

test_graph_builder_add_node_returns_index_in_addition_order:
    Each new node gets the next node index.
test_graph_builder_add_node_existing_id_merges_props:
    A repeated identifier keeps its index and merges its properties.
test_graph_builder_add_edge_missing_endpoint_raises_key_error:
    An edge whose source or target was not added raises KeyError.
test_graph_builder_freeze_orders_out_edges_by_source_stably:
    Out-edges are grouped by source and keep their addition order.
test_graph_builder_freeze_assigns_edge_keys_per_triple:
    Each edge key counts the earlier edges with the same source,
    target and edge type.
test_graph_builder_freeze_keeps_recorded_keys:
    A recorded edge key is kept; the others take the smallest free key.
test_graph_builder_freeze_repeated_key_raises_value_error:
    Two edges of a triple with the same recorded key raise.
test_graph_builder_freeze_builds_in_edges_by_target:
    The incoming slice of a node lists its in-edges in edge index
    order.
test_graph_builder_freeze_shares_equal_key_tuples:
    Nodes with the same property key set share one key tuple.
test_graph_builder_freeze_stores_properties_by_index:
    Node and edge property columns hold values by index.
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


def _out_edges(base: GraphBase, node: int) -> list[tuple[int, str, int]]:
    return [
        (base.out_dst[e], base.types[base.out_typ[e]], base.out_key[e])
        for e in range(base.out_off[node], base.out_off[node + 1])
    ]


def test_graph_builder_add_node_returns_index_in_addition_order() -> None:
    builder = GraphBuilder()

    assert [builder.add_node(n, {}) for n in ("b", "a", "c")] == [0, 1, 2]
    assert builder.freeze().ids == ["b", "a", "c"]


def test_graph_builder_add_node_existing_id_merges_props() -> None:
    builder = GraphBuilder()
    builder.add_node("1", {"a": 1, "b": 2})

    assert builder.add_node("1", {"b": 3}) == 0
    base = builder.freeze()
    assert base.index == {"1": 0}
    assert base.node_cols["a"][0] == 1
    assert base.node_cols["b"][0] == 3


@pytest.mark.parametrize(
    "src,dst",
    [
        ("9", "1"),  # source missing
        ("1", "9"),  # target missing
    ],
)
def test_graph_builder_add_edge_missing_endpoint_raises_key_error(
    src: str, dst: str
) -> None:
    builder = GraphBuilder()
    builder.add_node("1", {})

    with pytest.raises(KeyError) as excinfo:
        builder.add_edge(src, dst, "T", {})

    assert excinfo.value.args == ("9",)


def test_graph_builder_freeze_orders_out_edges_by_source_stably() -> None:
    builder = GraphBuilder()
    for nid in ("0", "1", "2"):
        builder.add_node(nid, {})
    builder.add_edge("1", "2", "B", {})
    builder.add_edge("0", "1", "A", {})
    builder.add_edge("1", "0", "A", {})

    base = builder.freeze()

    assert list(base.out_off) == [0, 1, 3, 3]
    assert _out_edges(base, 0) == [(1, "A", 0)]
    assert _out_edges(base, 1) == [(2, "B", 0), (0, "A", 0)]
    assert _out_edges(base, 2) == []


def test_graph_builder_freeze_assigns_edge_keys_per_triple() -> None:
    builder = GraphBuilder()
    for nid in ("0", "1"):
        builder.add_node(nid, {})
    builder.add_edge("0", "1", "R", {})
    builder.add_edge("0", "1", "S", {})
    builder.add_edge("0", "1", "R", {})

    base = builder.freeze()

    assert _out_edges(base, 0) == [(1, "R", 0), (1, "S", 0), (1, "R", 1)]


def test_graph_builder_freeze_keeps_recorded_keys() -> None:
    builder = GraphBuilder()
    for nid in ("0", "1"):
        builder.add_node(nid, {})
    builder.add_edge("0", "1", "R", {}, key=1)
    builder.add_edge("0", "1", "R", {})
    builder.add_edge("0", "1", "R", {})

    base = builder.freeze()

    assert _out_edges(base, 0) == [(1, "R", 1), (1, "R", 0), (1, "R", 2)]


def test_graph_builder_freeze_repeated_key_raises_value_error() -> None:
    builder = GraphBuilder()
    for nid in ("0", "1"):
        builder.add_node(nid, {})
    builder.add_edge("0", "1", "R", {}, key=0)
    builder.add_edge("0", "1", "R", {}, key=0)

    with pytest.raises(ValueError) as excinfo:
        builder.freeze()

    assert "duplicate" in excinfo.value.args[0]


def test_graph_builder_freeze_builds_in_edges_by_target() -> None:
    builder = GraphBuilder()
    for nid in ("0", "1", "2"):
        builder.add_node(nid, {})
    builder.add_edge("2", "1", "A", {})
    builder.add_edge("0", "1", "B", {})
    builder.add_edge("1", "1", "L", {})

    base = builder.freeze()

    assert list(base.in_off) == [0, 0, 3, 3]
    sources = [
        next(n for n in range(3) if base.out_off[n] <= e < base.out_off[n + 1])
        for e in base.in_edge[base.in_off[1] : base.in_off[2]]
    ]
    assert sources == [0, 1, 2]


def test_graph_builder_freeze_shares_equal_key_tuples() -> None:
    builder = GraphBuilder()
    builder.add_node("1", {"a": 1, "b": 2})
    builder.add_node("2", {"a": 3, "b": 4})
    builder.add_node("3", {"c": 5})

    base = builder.freeze()

    assert base.node_keys[0] is base.node_keys[1]
    assert base.node_keys[2] == ("c",)


def test_graph_builder_freeze_stores_properties_by_index() -> None:
    builder = GraphBuilder()
    builder.add_node("1", {"name": "x"})
    builder.add_node("2", {})
    builder.add_edge("1", "2", "T", {"w": 7})

    base = builder.freeze()

    assert base.node_cols["name"] == {0: "x"}
    assert base.node_keys[1] == ()
    assert base.edge_cols["w"] == {0: 7}
    assert base.edge_keys[0] == ("w",)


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
