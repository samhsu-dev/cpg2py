"""Storage for a directed multigraph.

The storage consists of a base layer and a delta layer.
"""

from __future__ import annotations

from typing import Any

from .._exceptions import NodeNotFoundError
from ._edge_id import EdgeArg, as_edge_id
from ._edge_id import EdgeId as EdgeId
from ._edge_key import edge_key
from ._storage_reads import StorageReads


class Storage(StorageReads):
    """Directed multigraph of a base layer and a delta layer.

    The base layer is an immutable GraphBase; every change goes to the
    delta layer, and every read merges both.
    """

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
        # A non-negative int is an edge key as it is, as in as_edge_id.
        if key is not None and (type(key) is not int or key < 0):
            key = edge_key(key)
        for node_id in (source, target):
            if not self.contains_node(node_id):
                raise NodeNotFoundError(node_id)
        if key is None:
            key = self._free_key(source, target, edge_type)
        edge = (source, target, edge_type, key)
        if self.contains_edge(edge):
            return edge
        self._added_edges[edge] = {}
        self._added_out.setdefault(source, []).append(edge)
        self._added_in.setdefault(target, []).append(edge)
        self._changes += 1
        return edge

    def _free_key(self, source: str, target: str, edge_type: str) -> int:
        """Return the smallest free edge key.

        Exclude keys held by edges with this source, target and edge
        type.
        """
        held = {
            e[3]
            for e in self._out_edges(source)
            if e[1] == target and e[2] == edge_type
        }
        key = 0
        while key in held:
            key += 1
        return key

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

    def remove_edge(self, edge_id: EdgeArg) -> bool:
        """Remove an edge; the edge keys of the other edges stay.

        Returns:
            True if the edge was removed, False if it is absent.
        """
        edge = as_edge_id(edge_id)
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

    # Graph properties

    def set_node_properties(self, node_id: str, properties: dict[str, Any]) -> None:
        """Merge properties into the node's dictionary.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        target = self._node_delta.writable(str(node_id))
        target.update({str(k): v for k, v in properties.items()})

    def set_node_property(self, node_id: str, name: str, value: Any) -> None:
        """Set the node property with property key name.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        self._node_delta.writable(str(node_id))[str(name)] = value

    def set_edge_properties(self, edge_id: EdgeArg, properties: dict[str, Any]) -> None:
        """Merge properties into the edge's dictionary.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        target = self._edge_delta.writable(as_edge_id(edge_id))
        target.update({str(k): v for k, v in properties.items()})

    def set_edge_property(self, edge_id: EdgeArg, name: str, value: Any) -> None:
        """Set the edge property with property key name.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        self._edge_delta.writable(as_edge_id(edge_id))[str(name)] = value
