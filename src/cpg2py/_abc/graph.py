from __future__ import annotations

import abc
from collections.abc import Iterable
from typing import Callable, Generic, TypeVar

from .edge import EdgeQuerier
from .node import NodeQuerier
from .storage import Storage

# Invariant type variables of the concrete node and edge classes; as
# Generic parameters they let type checkers infer them at call sites.
_GenericNode = TypeVar("_GenericNode", bound=NodeQuerier)
_GenericEdge = TypeVar("_GenericEdge", bound=EdgeQuerier)
_NodeCondition = Callable[[_GenericNode], bool]
_EdgeCondition = Callable[[_GenericEdge], bool]


def _always_true(_: object) -> bool:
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

    def __init__(self, target: Storage) -> None:
        """Initialize a graph querier.

        Args:
            target: Storage instance containing the graph
        """
        self.__graph: Storage = target

    @property
    def storage(self) -> Storage:
        """Return the underlying storage instance.

        Returns:
            Storage instance
        """
        return self.__graph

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
        where: _NodeCondition[_GenericNode] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return all nodes matching the condition.

        Args:
            where: Node condition filter

        Yields:
            Nodes matching the condition
        """
        for node_id in self.__graph.get_nodes():
            node = self.node(node_id)
            if where(node):
                yield node

    def first_node(
        self,
        where: _NodeCondition[_GenericNode] = _always_true,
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
        where: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericEdge]:
        """Return all edges matching the condition.

        Args:
            where: Edge condition filter

        Yields:
            Edges matching the condition
        """
        for source, target, edge_type, key in self.__graph.get_edges():
            edge = self.edge(source, target, edge_type, key)
            if where(edge):
                yield edge

    def successors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return the targets of the outgoing edges of node.

        Args:
            node: Node whose outgoing edges are followed
            where: Edge condition filter

        Yields:
            The target of each edge the condition accepts
        """
        for source, target, edge_type, key in self.__graph.out_edges(node.node_id):
            if where(self.edge(source, target, edge_type, key)):
                yield self.node(target)

    def predecessors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return the sources of the incoming edges of node.

        Args:
            node: Node whose incoming edges are followed
            where: Edge condition filter

        Yields:
            The source of each edge the condition accepts
        """
        for source, target, edge_type, key in self.__graph.in_edges(node.node_id):
            if where(self.edge(source, target, edge_type, key)):
                yield self.node(source)

    def __bfs_search(
        self,
        root: _GenericNode,
        where: _EdgeCondition[_GenericEdge],
        max_depth: int | None,
        reverse: bool,
    ) -> Iterable[_GenericNode]:
        """Return the nodes reachable from root in BFS order, not root.

        Args:
            root: Starting node
            where: Edge condition filter
            max_depth: Largest distance from root, or None for no limit
            reverse: If True, traverse backwards

        Yields:
            Nodes in BFS order (excluding root)
        """
        step = self.predecessors if reverse else self.successors
        seen = {root.node_id}
        level = [root]
        depth = 0
        while level and (max_depth is None or depth < max_depth):
            depth += 1
            next_level: list[_GenericNode] = []
            for current in level:
                for neighbour in step(current, where):
                    if neighbour.node_id not in seen:
                        seen.add(neighbour.node_id)
                        next_level.append(neighbour)
                        yield neighbour
            level = next_level

    def descendants(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = _always_true,
        max_depth: int | None = None,
    ) -> Iterable[_GenericNode]:
        """Return the descendants of node in BFS order, node excluded.

        Args:
            node: Node to start from
            where: Edge condition filter
            max_depth: Largest distance from node, counted in edges, or
                None for no limit

        Returns:
            Descendant nodes in BFS order

        Raises:
            ValueError: If max_depth is negative
        """
        _check_max_depth(max_depth)
        return self.__bfs_search(node, where, max_depth, reverse=False)

    def ancestors(
        self,
        node: _GenericNode,
        where: _EdgeCondition[_GenericEdge] = _always_true,
        max_depth: int | None = None,
    ) -> Iterable[_GenericNode]:
        """Return the ancestors of node in BFS order, node excluded.

        Args:
            node: Node to start from
            where: Edge condition filter
            max_depth: Largest distance from node, counted in edges, or
                None for no limit

        Returns:
            Ancestor nodes in BFS order

        Raises:
            ValueError: If max_depth is negative
        """
        _check_max_depth(max_depth)
        return self.__bfs_search(node, where, max_depth, reverse=True)


def _check_max_depth(max_depth: int | None) -> None:
    if max_depth is not None and max_depth < 0:
        raise ValueError(f"max_depth must be None or at least 0, not {max_depth}")
