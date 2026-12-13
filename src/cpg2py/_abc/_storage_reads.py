"""Storage reads.

Each read merges the base layer and the delta layer.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Iterator
from typing import Any

from .._exceptions import EdgeNotFoundError, NodeNotFoundError
from ._delta import BaseProperties, DeltaProperties
from ._edge_id import EdgeArg, EdgeId, as_edge_id
from .base import GraphBase, GraphBuilder


def _edge_not_found(edge: EdgeId) -> EdgeNotFoundError:
    return EdgeNotFoundError(*edge)


class StorageReads:
    """The layers of a storage and every read of them.

    The base layer is an immutable GraphBase; the delta layer holds
    what was added, changed and removed since, and every read merges
    both.
    """

    def __init__(self, base: GraphBase | None = None) -> None:
        """Initialize a storage over base, or over an empty base."""
        if base is None:
            base = GraphBuilder().freeze()
        self._base = base
        self._type_index = {t: i for i, t in enumerate(base.types)}
        node_props = BaseProperties(base.node_keys, base.node_cols)
        self._node_delta: DeltaProperties[str] = DeltaProperties(
            node_props, base.index.get, NodeNotFoundError
        )
        self._added_nodes = self._node_delta.added
        self._removed_nodes = self._node_delta.removed
        edge_props = BaseProperties(base.edge_keys, base.edge_cols)
        self._edge_delta: DeltaProperties[EdgeId] = DeltaProperties(
            edge_props, self._base_edge, _edge_not_found
        )
        self._added_edges = self._edge_delta.added
        self._removed_edges = self._edge_delta.removed
        self._added_out: dict[str, list[EdgeId]] = {}
        self._added_in: dict[str, list[EdgeId]] = {}
        self._changes = 0

    # Lookup

    def _base_node(self, nid: str) -> int | None:
        """Return the node index of a base node that is not removed."""
        idx = self._base.index.get(nid)
        if idx is None or idx in self._removed_nodes:
            return None
        return idx

    def _base_edge(self, eid: EdgeId) -> int | None:
        """Return the edge index of a base edge that is not removed."""
        sidx = self._base_node(eid[0])
        didx = self._base.index.get(eid[1])
        tidx = self._type_index.get(eid[2])
        if sidx is None or didx is None or tidx is None:
            return None
        base = self._base
        # Linear in the out-degree of the source
        # (design-storage.md Open Gaps).
        for e in range(base.out_off[sidx], base.out_off[sidx + 1]):
            if (
                base.out_dst[e] == didx
                and base.out_typ[e] == tidx
                and base.out_key[e] == eid[3]
                and e not in self._removed_edges
            ):
                return e
        return None

    def _base_edge_id(self, src: str, e: int) -> EdgeId:
        base = self._base
        return (
            src,
            base.ids[base.out_dst[e]],
            base.types[base.out_typ[e]],
            base.out_key[e],
        )

    def _base_source(self, e: int) -> str:
        """Return the source node of an edge index."""
        return self._base.ids[bisect_right(self._base.out_off, e) - 1]

    # Graph structure

    def contains_node(self, node_id: str) -> bool:
        """Return whether the node exists."""
        node_id = str(node_id)
        return node_id in self._added_nodes or self._base_node(node_id) is not None

    def contains_edge(self, edge_id: EdgeArg) -> bool:
        """Return whether the edge exists."""
        edge = as_edge_id(edge_id)
        return edge in self._added_edges or self._base_edge(edge) is not None

    def out_edges(self, node_id: str) -> Iterable[EdgeId]:
        """Yield the edges whose source is node_id, base edges first."""
        return self._out_edges(str(node_id))

    def _out_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self._base_node(nid)
        if idx is not None:
            base = self._base
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                if e not in self._removed_edges:
                    yield self._base_edge_id(nid, e)
        yield from self._added_out.get(nid, ())

    def in_edges(self, node_id: str) -> Iterable[EdgeId]:
        """Yield the edges whose target is node_id, base edges first."""
        return self._in_edges(str(node_id))

    def _in_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self._base_node(nid)
        if idx is not None:
            base = self._base
            for e in base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]:
                if e not in self._removed_edges:
                    yield self._base_edge_id(self._base_source(e), e)
        yield from self._added_in.get(nid, ())

    def successors(self, node_id: str) -> Iterable[str]:
        """Yield the target of each outgoing edge of node_id."""
        return (edge[1] for edge in self.out_edges(node_id))

    def predecessors(self, node_id: str) -> Iterable[str]:
        """Yield the source of each incoming edge of node_id."""
        return (edge[0] for edge in self.in_edges(node_id))

    def node_count(self) -> int:
        """Return the number of nodes."""
        base_nodes = len(self._base.ids) - len(self._removed_nodes)
        return base_nodes + len(self._added_nodes)

    def edge_count(self) -> int:
        """Return the number of edges."""
        base_edges = len(self._base.out_dst) - len(self._removed_edges)
        return base_edges + len(self._added_edges)

    # Graph properties

    def node_properties(self, node_id: str) -> dict[str, Any]:
        """Return a new dictionary of the node's properties.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        return dict(self._node_delta.current(str(node_id)))

    def node_property(self, node_id: str, name: str) -> Any | None:
        """Return the node property with property key name.

        Return None if the node lacks it.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        return self._node_delta.value(str(node_id), str(name))

    def edge_properties(self, edge_id: EdgeArg) -> dict[str, Any]:
        """Return a new dictionary of the edge's properties.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        return dict(self._edge_delta.current(as_edge_id(edge_id)))

    def edge_property(self, edge_id: EdgeArg, name: str) -> Any | None:
        """Return the edge property with property key name.

        Return None if the edge lacks it.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        return self._edge_delta.value(as_edge_id(edge_id), str(name))

    def __repr__(self) -> str:
        """Return the class name with the node and edge counts."""
        return f"Storage(nodes={self.node_count()}, edges={self.edge_count()})"

    # Graph contents

    def _check(self, started: int) -> None:
        if self._changes != started:
            raise RuntimeError("storage changed during iteration")

    def nodes(self) -> Iterable[str]:
        """Yield the base nodes, then the added nodes.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self._nodes(self._changes)

    def _nodes(self, started: int) -> Iterator[str]:
        removed = self._removed_nodes
        for idx, nid in enumerate(self._base.ids):
            self._check(started)
            if idx not in removed:
                yield nid
        for nid in self._added_nodes:
            self._check(started)
            yield nid
        # A change after the last item raises on the next request.
        self._check(started)

    def edges(self) -> Iterable[EdgeId]:
        """Yield the base edges, then the added edges.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self._edges(self._changes)

    def _edges(self, started: int) -> Iterator[EdgeId]:
        base = self._base
        removed = self._removed_edges
        for idx, nid in enumerate(base.ids):
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                self._check(started)
                if e not in removed:
                    yield self._base_edge_id(nid, e)
        for edge in self._added_edges:
            self._check(started)
            yield edge
        self._check(started)
