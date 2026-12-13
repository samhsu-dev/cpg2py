"""What a GraphBuilder recorded, and its edges in edge index order."""

from __future__ import annotations

from array import array
from collections.abc import MutableSequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, eq=False)
class Recorded:
    """The nodes and edges a GraphBuilder recorded.

    Attributes:
        ids: Node identifiers in node index order.
        index: Node index of each node identifier.
        node_cols: Node property values by property key and node index.
        src: Source node index of each edge, in addition order.
        dst: Target node index of each edge, in addition order.
        typ: Index into types of each edge, in addition order.
        keys: Edge key of each edge that was given one, by the position
            of the edge in addition order.
        types: Edge types.
        edge_cols: Edge property values by property key and position
            in addition order.
        named_in: Supplied incoming orders, per named edge type: the
            source node indices, target node indices and positions of
            its named edges, where the position counts named edges in
            call and source order.
        named_count: Number of named edges.
    """

    ids: list[str]
    index: dict[str, int]
    node_cols: dict[str, dict[int, Any]]
    src: array[int]
    dst: array[int]
    typ: array[int]
    keys: dict[int, int]
    types: list[str]
    edge_cols: dict[str, dict[int, Any]]
    named_in: dict[str, tuple[array[int], array[int], array[int]]]
    named_count: int


@dataclass(frozen=True, eq=False)
class Outgoing:
    """The edges in edge index order.

    Edges are sorted by source. Edges of one source keep addition order.

    Attributes:
        off: Start of the outgoing slice of each node; length is node
            count + 1.
        dst: Target node index of each edge index.
        typ: Edge type index of each edge index.
        key: Edge key of each edge index.
        old_of: Position in addition order of each edge index.
    """

    off: array[int]
    dst: array[int]
    typ: array[int]
    key: MutableSequence[int]
    old_of: array[int]
