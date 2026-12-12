"""Immutable base layer of a storage."""

from __future__ import annotations

from array import array
from collections.abc import MutableSequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, eq=False)
class GraphBase:
    """One immutable graph in compressed sparse row form.

    Attributes:
        ids: Node identifiers in node index order.
        index: Node index of each node identifier.
        node_keys: Property keys of each node, one shared tuple per
            distinct key set.
        node_cols: Node property values by property key and node index.
        out_off: Start of the outgoing slice of each node; length is
            node count + 1.
        out_dst: Target node index of each edge index.
        out_typ: Index into types of each edge index.
        out_key: Edge key of each edge index; a list when an edge key
            is too large for an array item.
        types: Edge types.
        in_off: Start of the incoming slice of each node.
        in_edge: Edge indices whose target is each node, in the order
            GraphBuilder.freeze gives them.
        edge_keys: Property keys of each edge index.
        edge_cols: Edge property values by property key and edge index.
    """

    ids: list[str]
    index: dict[str, int]
    node_keys: list[tuple[str, ...]]
    node_cols: dict[str, dict[int, Any]]
    out_off: array[int]
    out_dst: array[int]
    out_typ: array[int]
    out_key: MutableSequence[int]
    types: list[str]
    in_off: array[int]
    in_edge: array[int]
    edge_keys: list[tuple[str, ...]]
    edge_cols: dict[str, dict[int, Any]]
