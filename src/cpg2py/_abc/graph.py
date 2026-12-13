"""Base class for graph queriers.

It provides node and edge queries and traversal.
"""

from __future__ import annotations

import abc
from collections.abc import Callable, Iterable
from itertools import chain
from typing import Generic, TypeVar

from .edge import EdgeQuerier
from .node import NodeQuerier
from .storage import Storage

# Invariant type variables of the concrete node and edge classes; as
# Generic parameters they let type checkers infer them at call sites.
_GenericNode = TypeVar("_GenericNode", bound=NodeQuerier)
_GenericEdge = TypeVar("_GenericEdge", bound=EdgeQuerier)
_NodeCondition = Callable[[_GenericNode], bool]
_EdgeCondition = Callable[[_GenericEdge], bool]


def always_true(_: object) -> bool:
    """Accept every node or edge; the default query condition."""
    return True


class GraphQuerier(abc.ABC, Generic[_GenericNode, _GenericEdge]):
    """Base class for node and edge queries and graph traversal.

    The class is generic in its node and edge types; a concrete
    implementation names them, and every query returns those types:

    Example:
        class MyGraph(GraphQuerier[MyNode, MyEdge]):
            ...

    Type Parameters:
        _GenericNode: Node type returned by node() and related methods.
        _GenericEdge: Edge type returned by edge() and passed to edge
            conditions.

    Attributes:
        NodeCondition: Generic alias of a node predicate,
            Callable[[node], bool].
        EdgeCondition: Generic alias of an edge predicate,
            Callable[[edge], bool].
        storage: Storage the querier reads.
    """

    NodeCondition = _NodeCondition
    EdgeCondition = _EdgeCondition

    def __init__(self, storage: Storage) -> None:
        """Initialize a graph querier.

        Args:
            storage: Storage instance containing the graph
        """
        self._storage: Storage = storage

    @property
    def storage(self) -> Storage:
        """Return the underlying storage instance.

        Returns:
            Storage instance
        """
        return self._storage

    def _check_storage(self, node: NodeQuerier, name: str) -> None:
        """Refuse a node querier of another storage."""
        if not node._reads(self._storage):
            raise ValueError(
                f"{name} '{node.node_id}' is a node querier of another storage"
            )

    @abc.abstractmethod
    def node(self, node_id: str) -> _GenericNode:
        """Return a node by its identifier.

        Args:
            node_id: Node identifier to look up

        Returns:
            The node querier

        Raises:
            NodeNotFoundError: If the node is absent
        """
        raise NotImplementedError

    @abc.abstractmethod
    def edge(
        self, source: str, target: str, edge_type: str, key: int = 0
    ) -> _GenericEdge:
        """Return an edge by its source, target, edge type and edge key.

        Args:
            source: Source node identifier
            target: Target node identifier
            edge_type: Edge type
            key: Edge key

        Returns:
            The edge querier

        Raises:
            EdgeNotFoundError: If the edge is absent
        """
        raise NotImplementedError

    def nodes(
        self,
        where: _NodeCondition[_GenericNode] = always_true,
    ) -> Iterable[_GenericNode]:
        """Return all nodes matching the condition.

        Args:
            where: Node condition filter

        Yields:
            Nodes matching the condition
        """
        for node_id in self._storage.nodes():
            node = self.node(node_id)
            if where(node):
                yield node

    def first_node(
        self,
        where: _NodeCondition[_GenericNode] = always_true,
    ) -> _GenericNode | None:
        """Return the first node matching the condition.

        Args:
            where: Node condition filter

        Returns:
            First matching node, or None if no match
        """
        return next(iter(self.nodes(where)), None)

    def edges(
        self,
        where: _EdgeCondition[_GenericEdge] = always_true,
    ) -> Iterable[_GenericEdge]:
        """Return all edges matching the condition.

        Args:
            where: Edge condition filter

        Yields:
            Edges matching the condition
        """
        for source, target, edge_type, key in self._storage.edges():
            edge = self.edge(source, target, edge_type, key)
            if where(edge):
                yield edge

    def successors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = always_true,
    ) -> Iterable[_GenericNode]:
        """Return the targets of the outgoing edges of node.

        Args:
            node: Node whose outgoing edges are followed
            where: Edge condition filter

        Returns:
            The target of each edge the condition accepts

        Raises:
            ValueError: If node is a node querier of another storage.
        """
        self._check_storage(node, "node")
        return self._successors(node.node_id, where)

    def _successors(
        self, node_id: str, where: _EdgeCondition[_GenericEdge]
    ) -> Iterable[_GenericNode]:
        for source, target, edge_type, key in self._storage.out_edges(node_id):
            if where(self.edge(source, target, edge_type, key)):
                yield self.node(target)

    def predecessors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = always_true,
    ) -> Iterable[_GenericNode]:
        """Return the sources of the incoming edges of node.

        Args:
            node: Node whose incoming edges are followed
            where: Edge condition filter

        Returns:
            The source of each edge the condition accepts

        Raises:
            ValueError: If node is a node querier of another storage.
        """
        self._check_storage(node, "node")
        return self._predecessors(node.node_id, where)

    def _predecessors(
        self, node_id: str, where: _EdgeCondition[_GenericEdge]
    ) -> Iterable[_GenericNode]:
        for source, target, edge_type, key in self._storage.in_edges(node_id):
            if where(self.edge(source, target, edge_type, key)):
                yield self.node(source)

    def descendants(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = always_true,
        max_depth: int | None = None,
    ) -> Iterable[_GenericNode]:
        """Return descendants in BFS order, excluding node.

        Args:
            node: Starting node
            where: Condition on outgoing edges
            max_depth: Maximum number of edges, or None for no limit

        Returns:
            Descendants in breadth-first order, each at most once

        Raises:
            ValueError: If node belongs to another storage or
                max_depth is neither None nor a non-negative int
                (excluding bool).
        """
        self._check_storage(node, "node")
        _check_max_depth(max_depth)
        return _bfs(node, lambda n: self._successors(n.node_id, where), max_depth)

    def ancestors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = always_true,
        max_depth: int | None = None,
    ) -> Iterable[_GenericNode]:
        """Return ancestors in BFS order, excluding node.

        Args:
            node: Starting node
            where: Condition on incoming edges
            max_depth: Maximum number of edges, or None for no limit

        Returns:
            Ancestors in breadth-first order, each at most once

        Raises:
            ValueError: If node belongs to another storage or
                max_depth is neither None nor a non-negative int
                (excluding bool).
        """
        self._check_storage(node, "node")
        _check_max_depth(max_depth)
        return _bfs(node, lambda n: self._predecessors(n.node_id, where), max_depth)


def _bfs(
    root: _GenericNode,
    step: Callable[[_GenericNode], Iterable[_GenericNode]],
    max_depth: int | None,
) -> Iterable[_GenericNode]:
    # Yields the nodes within max_depth steps of root, nearest first.
    seen = {root.node_id}
    level = [root]
    depth = 0
    while level and (max_depth is None or depth < max_depth):
        depth += 1
        next_level: list[_GenericNode] = []
        for neighbour in chain.from_iterable(map(step, level)):
            if neighbour.node_id not in seen:
                seen.add(neighbour.node_id)
                next_level.append(neighbour)
                yield neighbour
        level = next_level


def _check_max_depth(max_depth: int | None) -> None:
    # A bool and a float are refused, whatever their value.
    if max_depth is not None and (type(max_depth) is not int or max_depth < 0):
        raise ValueError(
            f"max_depth must be None or an int of at least 0, not {max_depth!r}"
        )
