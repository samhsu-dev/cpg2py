"""Tests of the edge keys the base layer builder assigns
(cpg2py._abc._freeze).

test_graph_builder_freeze_recorded_key_wins_over_earlier_free_edge:
    A recorded edge key is kept whatever the addition order; an edge
    without one takes the smallest edge key no recorded key and no
    earlier edge without a key holds.
test_graph_builder_freeze_two_equal_recorded_keys_raise_value_error:
    Two edges of one source, target and edge type with the same
    recorded key raise ValueError, which names the three.
test_graph_builder_freeze_equal_recorded_keys_of_other_triples_load:
    The same recorded key under another target or edge type is kept.
test_graph_builder_freeze_key_above_array_range_is_kept:
    A recorded edge key of 2**32 or of many digits is stored as given,
    beside the keys of the other edges.
test_graph_builder_more_edge_types_than_a_short_index_holds:
    A graph of 65537 edge types keeps the edge type of every edge.
"""

from __future__ import annotations

import pytest

from cpg2py._abc import Storage
from cpg2py._abc.base import GraphBuilder


def _builder() -> GraphBuilder:
    builder = GraphBuilder()
    for nid in ("0", "1", "2"):
        builder.add_node(nid, {})
    return builder


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        # no key, then the key the first edge would have taken
        pytest.param([None, 0], [1, 0], id="free-then-zero"),
        pytest.param([0, None], [0, 1], id="zero-then-free"),
        pytest.param([None, 1, None, 0], [2, 1, 3, 0], id="mixed"),
        pytest.param([None, 5, None], [0, 5, 1], id="gap-is-kept"),
    ],
)
def test_graph_builder_freeze_recorded_key_wins_over_earlier_free_edge(
    keys: list[int | None], expected: list[int]
) -> None:
    builder = _builder()
    for key in keys:
        builder.add_edge("0", "1", "R", {}, key)

    storage = Storage(builder.freeze())

    assert [edge[3] for edge in storage.edges()] == expected


def test_graph_builder_freeze_two_equal_recorded_keys_raise_value_error() -> None:
    builder = _builder()
    builder.add_edge("0", "1", "R", {}, key=4)
    builder.add_edge("0", "1", "R", {}, key=4)

    with pytest.raises(ValueError) as excinfo:
        builder.freeze()

    assert excinfo.value.args[0] == ("duplicate edge key 4 from '0' to '1' of type 'R'")


def test_graph_builder_freeze_equal_recorded_keys_of_other_triples_load() -> None:
    builder = _builder()
    builder.add_edge("0", "1", "R", {}, key=4)
    builder.add_edge("0", "2", "R", {}, key=4)
    builder.add_edge("0", "1", "S", {}, key=4)

    storage = Storage(builder.freeze())

    assert list(storage.edges()) == [
        ("0", "1", "R", 4),
        ("0", "2", "R", 4),
        ("0", "1", "S", 4),
    ]


@pytest.mark.parametrize(
    "key",
    [
        pytest.param(2**32 - 1, id="last-of-32-bits"),
        pytest.param(2**32, id="first-above-32-bits"),
        pytest.param(int("9" * 600) ** 8, id="many-digits"),
    ],
)
def test_graph_builder_freeze_key_above_array_range_is_kept(key: int) -> None:
    builder = _builder()
    builder.add_edge("0", "1", "R", {"w": 1}, key)
    builder.add_edge("0", "1", "R", {})
    builder.add_edge("1", "2", "R", {})

    storage = Storage(builder.freeze())

    assert [edge[3] == key for edge in storage.edges()] == [True, False, False]
    assert [edge[3] for edge in storage.edges()][1:] == [0, 0]
    assert storage.edge_property(("0", "1", "R", key), "w") == 1
    assert [edge[3] == key for edge in storage.in_edges("1")] == [True, False]


def test_graph_builder_more_edge_types_than_a_short_index_holds() -> None:
    builder = _builder()
    count = 65537
    for number in range(count):
        builder.add_edge("0", "1", f"T{number}", {})

    storage = Storage(builder.freeze())

    types = [edge[2] for edge in storage.out_edges("0")]
    assert types == [f"T{number}" for number in range(count)]
    assert storage.contains_edge(("0", "1", "T65536"))
