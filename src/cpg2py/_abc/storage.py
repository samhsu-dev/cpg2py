"""The storage: a directed multigraph of a base layer and a delta
layer."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Iterator
from typing import Any, Union

from .._exceptions import EdgeNotFoundError, NodeNotFoundError
from ._delta import DeltaProperties
from ._edge_key import edge_key
from .base import GraphBase, GraphBuilder

EdgeId = tuple[str, str, str, int]
"""Edge identifier: (source, target, edge type, edge key)."""

# Evaluated at import, where Python before 3.10 has no `X | Y` of types.
_EdgeArg = Union[EdgeId, tuple[str, str, str]]


def _edge_id(edge_id: _EdgeArg | tuple[Any, ...]) -> EdgeId:
    """Convert an edge identifier; a 3-tuple names edge key 0.

    Raises:
        ValueError: If edge_id is not a tuple of three or four items,
            or the edge key check refuses its edge key.
    """
    if isinstance(edge_id, tuple):
        if len(edge_id) == 4:
            source, target, edge_type, key = edge_id
            # An identifier a storage returned is used as it is.
            if type(key) is not int or key < 0:
                key = edge_key(key)
            elif type(source) is type(target) is type(edge_type) is str:
                return edge_id
            return (str(source), str(target), str(edge_type), key)
        if len(edge_id) == 3:
            return (str(edge_id[0]), str(edge_id[1]), str(edge_id[2]), 0)
    raise ValueError("an edge identifier is a tuple of three or four items")


def _edge_not_found(edge: EdgeId) -> EdgeNotFoundError:
    return EdgeNotFoundError(*edge)


class Storage:
    """Directed multigraph of a base layer and a delta layer.

    The base layer is an immutable GraphBase; every change goes to the
    delta layer, and every read merges both.
    """

    def __init__(self, base: GraphBase | None = None) -> None:
        """Initialize a storage over base, or over an empty base."""
        if base is None:
            base = GraphBuilder().freeze()
        self._base = base
        self._type_index = {t: i for i, t in enumerate(base.types)}
        self._node_delta: DeltaProperties[str] = DeltaProperties(
            base.node_keys, base.node_cols, base.index.get, NodeNotFoundError
        )
        self._added_nodes = self._node_delta.added
        self._removed_nodes = self._node_delta.removed
        self._edge_delta: DeltaProperties[EdgeId] = DeltaProperties(
            base.edge_keys, base.edge_cols, self._base_edge, _edge_not_found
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

    def add_node(self, node_id: str) -> bool:
        """Add a node with no properties.

        Returns:
            True if the node was added, False if it exists.
        """
        node_id = str(node_id)
        if self.contains_node(node_id):
            return False
        self._added_nodes[node_id] = {}
        self._changes += 1
        return True

    def contains_node(self, node_id: str) -> bool:
        """Return whether the node exists."""
        node_id = str(node_id)
        return node_id in self._added_nodes or self._base_node(node_id) is not None

    def add_edge(
        self, source: str, target: str, edge_type: str, key: int | None = None
    ) -> EdgeId:
        """Add an edge with no properties.

        Args:
            source: Node identifier of the source.
            target: Node identifier of the target.
            edge_type: Edge type.
            key: Edge key. None takes the smallest edge key that no edge
                with the same source, target and edge type holds.

        Returns:
            The edge identifier of the added edge. When key names an
            edge the storage holds, nothing is added and the identifier
            of that edge is returned.

        Raises:
            ValueError: If the edge key check refuses key.
            NodeNotFoundError: If source or target is not a node; the
                storage stays unchanged.
        """
        source, target, edge_type = str(source), str(target), str(edge_type)
        # A non-negative int is an edge key as it is, as in _edge_id.
        if key is not None and (type(key) is not int or key < 0):
            key = edge_key(key)
        for node_id in (source, target):
            if not self.contains_node(node_id):
                raise NodeNotFoundError(node_id)
        if key is None:
            held = {
                e[3]
                for e in self._out_edges(source)
                if e[1] == target and e[2] == edge_type
            }
            key = 0
            while key in held:
                key += 1
        edge = (source, target, edge_type, key)
        if self.contains_edge(edge):
            return edge
        self._added_edges[edge] = {}
        self._added_out.setdefault(source, []).append(edge)
        self._added_in.setdefault(target, []).append(edge)
        self._changes += 1
        return edge

    def contains_edge(self, edge_id: _EdgeArg) -> bool:
        """Return whether the edge exists."""
        edge = _edge_id(edge_id)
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

    def set_node_properties(self, node_id: str, properties: dict[str, Any]) -> None:
        """Merge properties into the node's dictionary.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        target = self._node_delta.writable(str(node_id))
        target.update({str(k): v for k, v in properties.items()})

    def node_properties(self, node_id: str) -> dict[str, Any]:
        """Return a new dictionary of the node's properties.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        return dict(self._node_delta.current(str(node_id)))

    def set_node_property(self, node_id: str, name: str, value: Any) -> None:
        """Set the node property with property key name.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        self._node_delta.writable(str(node_id))[str(name)] = value

    def node_property(self, node_id: str, name: str) -> Any | None:
        """Return the node property with property key name; None if
        the node lacks it.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        return self._node_delta.value(str(node_id), str(name))

    def set_edge_properties(
        self, edge_id: _EdgeArg, properties: dict[str, Any]
    ) -> None:
        """Merge properties into the edge's dictionary.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        target = self._edge_delta.writable(_edge_id(edge_id))
        target.update({str(k): v for k, v in properties.items()})

    def edge_properties(self, edge_id: _EdgeArg) -> dict[str, Any]:
        """Return a new dictionary of the edge's properties.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        return dict(self._edge_delta.current(_edge_id(edge_id)))

    def set_edge_property(self, edge_id: _EdgeArg, name: str, value: Any) -> None:
        """Set the edge property with property key name.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        self._edge_delta.writable(_edge_id(edge_id))[str(name)] = value

    def edge_property(self, edge_id: _EdgeArg, name: str) -> Any | None:
        """Return the edge property with property key name; None if
        the edge lacks it.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        return self._edge_delta.value(_edge_id(edge_id), str(name))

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

    def remove_node(self, node_id: str) -> bool:
        """Remove a node, its properties and every edge incident to it.

        Returns:
            True if the node was removed, False if it is absent.
        """
        node_id = str(node_id)
        if self._added_nodes.pop(node_id, None) is None:
            idx = self._base_node(node_id)
            if idx is None:
                return False
            self._remove_base_node(idx)
        for edge in list(self._added_out.get(node_id, ())):
            self._remove_added_edge(edge)
        for edge in list(self._added_in.get(node_id, ())):
            self._remove_added_edge(edge)
        self._changes += 1
        return True

    def _remove_base_node(self, idx: int) -> None:
        base = self._base
        self._removed_nodes.add(idx)
        self._node_delta.changed.pop(idx, None)
        incident = [*range(base.out_off[idx], base.out_off[idx + 1])]
        incident += base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]
        for e in incident:
            self._removed_edges.add(e)
            self._edge_delta.changed.pop(e, None)

    def _remove_added_edge(self, edge: EdgeId) -> None:
        del self._added_edges[edge]
        self._added_out[edge[0]].remove(edge)
        self._added_in[edge[1]].remove(edge)

    def remove_edge(self, edge_id: _EdgeArg) -> bool:
        """Remove an edge; the edge keys of the other edges stay.

        Returns:
            True if the edge was removed, False if it is absent.
        """
        edge = _edge_id(edge_id)
        if edge in self._added_edges:
            self._remove_added_edge(edge)
        else:
            idx = self._base_edge(edge)
            if idx is None:
                return False
            self._removed_edges.add(idx)
            self._edge_delta.changed.pop(idx, None)
        self._changes += 1
        return True
