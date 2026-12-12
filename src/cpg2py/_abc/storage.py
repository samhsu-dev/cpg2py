from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Iterator
from typing import Any, Tuple, Union

from .._exceptions import EdgeNotFoundError, NodeNotFoundError
from .._logger import get_logger
from .base import GraphBase, GraphBuilder

logger = get_logger(__name__)

EdgeId = Tuple[str, str, str, int]
"""Edge identifier: (source, target, edge type, edge key)."""

_EdgeArg = Union[EdgeId, Tuple[str, str, str]]


def _edge_id(edge_id: _EdgeArg | tuple[Any, ...]) -> EdgeId:
    """Convert an edge identifier; a 3-tuple names edge key 0."""
    key = int(edge_id[3]) if len(edge_id) > 3 else 0
    return (str(edge_id[0]), str(edge_id[1]), str(edge_id[2]), key)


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
        self.__base = base
        self.__type_index = {t: i for i, t in enumerate(base.types)}
        self.__removed_nodes: set[int] = set()
        self.__node_props: dict[int, dict[str, Any]] = {}
        self.__added_nodes: dict[str, dict[str, Any]] = {}
        self.__removed_edges: set[int] = set()
        self.__edge_props: dict[int, dict[str, Any]] = {}
        self.__added_edges: dict[EdgeId, dict[str, Any]] = {}
        self.__added_out: dict[str, list[EdgeId]] = {}
        self.__added_in: dict[str, list[EdgeId]] = {}
        self.__changes = 0

    # Lookup

    def __base_node(self, nid: str) -> int | None:
        """Return the node index of a base node that is not removed."""
        idx = self.__base.index.get(nid)
        if idx is None or idx in self.__removed_nodes:
            return None
        return idx

    def __base_edge(self, eid: EdgeId) -> int | None:
        """Return the edge index of a base edge that is not removed."""
        src = self.__base_node(eid[0])
        dst = self.__base.index.get(eid[1])
        typ = self.__type_index.get(eid[2])
        if src is None or dst is None or typ is None:
            return None
        base = self.__base
        # Linear in the out-degree of the source
        # (design-storage.md Open Gaps).
        for e in range(base.out_off[src], base.out_off[src + 1]):
            if (
                base.out_dst[e] == dst
                and base.out_typ[e] == typ
                and base.out_key[e] == eid[3]
                and e not in self.__removed_edges
            ):
                return e
        return None

    def __base_edge_id(self, src: str, e: int) -> EdgeId:
        base = self.__base
        return (
            src,
            base.ids[base.out_dst[e]],
            base.types[base.out_typ[e]],
            base.out_key[e],
        )

    def __base_source(self, e: int) -> str:
        """Return the source node of an edge index."""
        return self.__base.ids[bisect_right(self.__base.out_off, e) - 1]

    # Graph structure

    def add_node(self, node_id: str) -> bool:
        """Add a node with no properties.

        Returns:
            True if the node was added, False if it exists.
        """
        node_id = str(node_id)
        if self.contains_node(node_id):
            return False
        self.__added_nodes[node_id] = {}
        self.__changes += 1
        return True

    def contains_node(self, node_id: str) -> bool:
        """Return whether the node exists."""
        node_id = str(node_id)
        return node_id in self.__added_nodes or self.__base_node(node_id) is not None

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
            NodeNotFoundError: If source or target is not a node; the
                storage stays unchanged.
        """
        source, target, edge_type = str(source), str(target), str(edge_type)
        for node_id in (source, target):
            if not self.contains_node(node_id):
                raise NodeNotFoundError(node_id)
        if key is None:
            held = {
                e[3]
                for e in self.__out_edges(source)
                if e[1] == target and e[2] == edge_type
            }
            key = 0
            while key in held:
                key += 1
        edge = (source, target, edge_type, int(key))
        if self.contains_edge(edge):
            return edge
        self.__added_edges[edge] = {}
        self.__added_out.setdefault(source, []).append(edge)
        self.__added_in.setdefault(target, []).append(edge)
        self.__changes += 1
        return edge

    def contains_edge(self, edge_id: _EdgeArg) -> bool:
        """Return whether the edge exists."""
        edge = _edge_id(edge_id)
        return edge in self.__added_edges or self.__base_edge(edge) is not None

    def out_edges(self, node_id: str) -> Iterable[EdgeId]:
        """Yield the edges whose source is node_id, base edges first."""
        return self.__out_edges(str(node_id))

    def __out_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self.__base_node(nid)
        if idx is not None:
            base = self.__base
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                if e not in self.__removed_edges:
                    yield self.__base_edge_id(nid, e)
        yield from self.__added_out.get(nid, ())

    def in_edges(self, node_id: str) -> Iterable[EdgeId]:
        """Yield the edges whose target is node_id, base edges first."""
        return self.__in_edges(str(node_id))

    def __in_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self.__base_node(nid)
        if idx is not None:
            base = self.__base
            for e in base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]:
                if e not in self.__removed_edges:
                    yield self.__base_edge_id(self.__base_source(e), e)
        yield from self.__added_in.get(nid, ())

    def successors(self, node_id: str) -> Iterable[str]:
        """Yield the target of each outgoing edge of node_id."""
        return (edge[1] for edge in self.out_edges(node_id))

    def predecessors(self, node_id: str) -> Iterable[str]:
        """Yield the source of each incoming edge of node_id."""
        return (edge[0] for edge in self.in_edges(node_id))

    def node_count(self) -> int:
        """Return the number of nodes."""
        base_nodes = len(self.__base.ids) - len(self.__removed_nodes)
        return base_nodes + len(self.__added_nodes)

    def edge_count(self) -> int:
        """Return the number of edges."""
        base_edges = len(self.__base.out_dst) - len(self.__removed_edges)
        return base_edges + len(self.__added_edges)

    # Graph properties

    def __props(
        self,
        idx: int,
        changed: dict[int, dict[str, Any]],
        keys: list[tuple[str, ...]],
        cols: dict[str, dict[int, Any]],
    ) -> dict[str, Any]:
        """Return the current property dictionary of a base element."""
        props = changed.get(idx)
        if props is not None:
            return props
        return {key: cols[key][idx] for key in keys[idx]}

    def __writable_node(self, node_id: str) -> dict[str, Any]:
        """Return the delta dict of a node, copying base props."""
        props = self.__added_nodes.get(node_id)
        if props is not None:
            return props
        idx = self.__base_node(node_id)
        if idx is None:
            raise NodeNotFoundError(node_id)
        base = self.__base
        props = self.__props(idx, self.__node_props, base.node_keys, base.node_cols)
        self.__node_props[idx] = props
        return props

    def __writable_edge(self, edge: EdgeId) -> dict[str, Any]:
        """Return the delta dict of an edge, copying base props."""
        props = self.__added_edges.get(edge)
        if props is not None:
            return props
        idx = self.__base_edge(edge)
        if idx is None:
            raise _edge_not_found(edge)
        base = self.__base
        props = self.__props(idx, self.__edge_props, base.edge_keys, base.edge_cols)
        self.__edge_props[idx] = props
        return props

    def set_node_properties(self, node_id: str, properties: dict[str, Any]) -> None:
        """Merge properties into the node's dictionary.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        target = self.__writable_node(str(node_id))
        target.update({str(k): v for k, v in properties.items()})

    def node_properties(self, node_id: str) -> dict[str, Any]:
        """Return a new dictionary of the node's properties.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        node_id = str(node_id)
        props = self.__added_nodes.get(node_id)
        if props is not None:
            return dict(props)
        idx = self.__base_node(node_id)
        if idx is None:
            raise NodeNotFoundError(node_id)
        base = self.__base
        return dict(
            self.__props(idx, self.__node_props, base.node_keys, base.node_cols)
        )

    def set_node_property(self, node_id: str, name: str, value: Any) -> None:
        """Set the node property with property key name.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        self.__writable_node(str(node_id))[str(name)] = value

    def node_property(self, node_id: str, name: str) -> Any | None:
        """Return the node property with property key name; None if
        the node lacks it.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        node_id, key = str(node_id), str(name)
        props = self.__added_nodes.get(node_id)
        if props is not None:
            return props.get(key)
        idx = self.__base_node(node_id)
        if idx is None:
            raise NodeNotFoundError(node_id)
        changed = self.__node_props.get(idx)
        if changed is not None:
            return changed.get(key)
        return self.__base.node_cols.get(key, {}).get(idx)

    def set_edge_properties(
        self, edge_id: _EdgeArg, properties: dict[str, Any]
    ) -> None:
        """Merge properties into the edge's dictionary.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        target = self.__writable_edge(_edge_id(edge_id))
        target.update({str(k): v for k, v in properties.items()})

    def edge_properties(self, edge_id: _EdgeArg) -> dict[str, Any]:
        """Return a new dictionary of the edge's properties.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        edge = _edge_id(edge_id)
        props = self.__added_edges.get(edge)
        if props is not None:
            return dict(props)
        idx = self.__base_edge(edge)
        if idx is None:
            raise _edge_not_found(edge)
        base = self.__base
        return dict(
            self.__props(idx, self.__edge_props, base.edge_keys, base.edge_cols)
        )

    def set_edge_property(self, edge_id: _EdgeArg, name: str, value: Any) -> None:
        """Set the edge property with property key name.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        self.__writable_edge(_edge_id(edge_id))[str(name)] = value

    def edge_property(self, edge_id: _EdgeArg, name: str) -> Any | None:
        """Return the edge property with property key name; None if
        the edge lacks it.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        edge, key = _edge_id(edge_id), str(name)
        props = self.__added_edges.get(edge)
        if props is not None:
            return props.get(key)
        idx = self.__base_edge(edge)
        if idx is None:
            raise _edge_not_found(edge)
        changed = self.__edge_props.get(idx)
        if changed is not None:
            return changed.get(key)
        return self.__base.edge_cols.get(key, {}).get(idx)

    def __repr__(self) -> str:
        """Return a string representation of the graph."""
        return f"MultiDiGraph(nodes={self.node_count()}, edges={self.edge_count()})"

    # Graph contents

    def __check(self, started: int) -> None:
        if self.__changes != started:
            raise RuntimeError("storage changed during iteration")

    def nodes(self) -> Iterable[str]:
        """Yield the base nodes, then the added nodes.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self.__nodes(self.__changes)

    def __nodes(self, started: int) -> Iterator[str]:
        removed = self.__removed_nodes
        for idx, nid in enumerate(self.__base.ids):
            self.__check(started)
            if idx not in removed:
                yield nid
        for nid in self.__added_nodes:
            self.__check(started)
            yield nid

    def edges(self) -> Iterable[EdgeId]:
        """Yield the base edges, then the added edges.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self.__edges(self.__changes)

    def __edges(self, started: int) -> Iterator[EdgeId]:
        base = self.__base
        removed = self.__removed_edges
        for idx, nid in enumerate(base.ids):
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                self.__check(started)
                if e not in removed:
                    yield self.__base_edge_id(nid, e)
        for edge in self.__added_edges:
            self.__check(started)
            yield edge

    def remove_node(self, node_id: str) -> bool:
        """Remove a node, its properties and every edge incident to it.

        Returns:
            True if the node was removed, False if it is absent.
        """
        node_id = str(node_id)
        if self.__added_nodes.pop(node_id, None) is None:
            idx = self.__base_node(node_id)
            if idx is None:
                return False
            self.__remove_base_node(idx)
        for edge in list(self.__added_out.get(node_id, ())):
            self.__remove_added_edge(edge)
        for edge in list(self.__added_in.get(node_id, ())):
            self.__remove_added_edge(edge)
        self.__changes += 1
        return True

    def __remove_base_node(self, idx: int) -> None:
        base = self.__base
        self.__removed_nodes.add(idx)
        self.__node_props.pop(idx, None)
        incident = [*range(base.out_off[idx], base.out_off[idx + 1])]
        incident += base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]
        for e in incident:
            self.__removed_edges.add(e)
            self.__edge_props.pop(e, None)

    def __remove_added_edge(self, edge: EdgeId) -> None:
        del self.__added_edges[edge]
        self.__added_out[edge[0]].remove(edge)
        self.__added_in[edge[1]].remove(edge)

    def remove_edge(self, edge_id: _EdgeArg) -> bool:
        """Remove an edge; the edge keys of the other edges stay.

        Returns:
            True if the edge was removed, False if it is absent.
        """
        edge = _edge_id(edge_id)
        if edge in self.__added_edges:
            self.__remove_added_edge(edge)
        else:
            idx = self.__base_edge(edge)
            if idx is None:
                return False
            self.__removed_edges.add(idx)
            self.__edge_props.pop(idx, None)
        self.__changes += 1
        return True
