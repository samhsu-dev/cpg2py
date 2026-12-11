from __future__ import annotations

import abc
from collections import deque
from collections.abc import Iterable
from typing import Callable, Generic, TypeVar

from .edge import AbcEdgeQuerier
from .node import AbcNodeQuerier
from .storage import Storage

# Invariant type variables of the concrete node and edge classes; as
# Generic parameters they let type checkers infer them at call sites.
_GenericNode = TypeVar("_GenericNode", bound=AbcNodeQuerier)
_GenericEdge = TypeVar("_GenericEdge", bound=AbcEdgeQuerier)
_NodeCondition = Callable[[_GenericNode], bool]
_EdgeCondition = Callable[[_GenericEdge], bool]


def _always_true(_: object) -> bool:
    """Accept every node or edge; the default query condition."""
    return True


class AbcGraphQuerier(abc.ABC, Generic[_GenericNode, _GenericEdge]):
    """Base class for node and edge queries and graph traversal.

    The class is generic in its node and edge types; a concrete
    implementation names them, and every query returns those types:

    Example:
        class MyGraph(AbcGraphQuerier[MyNode, MyEdge]):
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

    def __init__(self, target: Storage, maxdepth: int = -1) -> None:
        """Initialize a graph querier.

        Args:
            target: Storage instance containing the graph
            maxdepth: Maximum traversal depth, or -1 for no limit
        """
        self.__graph: Storage = target
        self.__maxdepth: int = maxdepth

    @property
    def storage(self) -> Storage:
        """Return the underlying storage instance.

        Returns:
            Storage instance
        """
        return self.__graph

    @abc.abstractmethod
    def node(self, whose_id_is: str) -> _GenericNode | None:
        """Return a node by its ID.

        Args:
            whose_id_is: Node ID to look up

        Returns:
            Node instance if found, None otherwise
        """
        raise NotImplementedError

    @abc.abstractmethod
    def edge(self, fid: str, tid: str, eid: str, key: int = 0) -> _GenericEdge | None:
        """Return an edge by its source, target, edge type and edge key.

        Args:
            fid: Source node ID
            tid: Target node ID
            eid: Edge type/ID
            key: Edge key

        Returns:
            Edge instance if found, None otherwise
        """
        raise NotImplementedError

    def nodes(
        self,
        who_satisifies: _NodeCondition[_GenericNode] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return all nodes matching the condition.

        Args:
            who_satisifies: Node condition filter

        Yields:
            Nodes matching the condition
        """
        for nid in self.__graph.get_nodes():
            cur_node = self.node(whose_id_is=nid)
            if cur_node and who_satisifies(cur_node):
                yield cur_node

    def first_node(
        self,
        who_satisifies: _NodeCondition[_GenericNode] = _always_true,
    ) -> _GenericNode | None:
        """Return the first node matching the condition.

        Args:
            who_satisifies: Node condition filter

        Returns:
            First matching node, or None if no match
        """
        return next(iter(self.nodes(who_satisifies)), None)

    def edges(
        self,
        who_satisifies: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericEdge]:
        """Return all edges matching the condition.

        Args:
            who_satisifies: Edge condition filter

        Yields:
            Edges matching the condition
        """
        for from_id, to_id, edge_type, key in self.__graph.get_edges():
            cur_edge = self.edge(from_id, to_id, edge_type, key)
            if cur_edge and who_satisifies(cur_edge):
                yield cur_edge

    def succ(
        self,
        of: _GenericNode,
        who_satisifies: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return successor nodes connected to the input node.

        Args:
            of: Source node
            who_satisifies: Edge condition filter

        Yields:
            Successor nodes matching the condition
        """
        for src, dst, edge_type, key in self.__graph.out_edges(of.node_id):
            edge = self.edge(src, dst, edge_type, key)
            if edge and who_satisifies(edge):
                node = self.node(whose_id_is=dst)
                if node:
                    yield node

    def prev(
        self,
        of: _GenericNode,
        who_satisifies: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return predecessor nodes connected to the input node.

        Args:
            of: Target node
            who_satisifies: Edge condition filter

        Yields:
            Predecessor nodes matching the condition
        """
        for src, dst, edge_type, key in self.__graph.in_edges(of.node_id):
            edge = self.edge(src, dst, edge_type, key)
            if edge and who_satisifies(edge):
                node = self.node(whose_id_is=src)
                if node:
                    yield node

    def __bfs_search(
        self,
        root: _GenericNode,
        condition: _EdgeCondition[_GenericEdge],
        reverse: bool,
    ) -> Iterable[_GenericNode]:
        """Return the nodes reachable from root in BFS order, not root.

        Args:
            root: Starting node
            condition: Edge condition filter
            reverse: If True, traverse backwards

        Yields:
            Nodes in BFS order (excluding root)
        """
        if root is None:
            return
        visited_nids: list[str] = []
        nodes_queue: deque[_GenericNode | None] = deque([root, None])
        depth = self.__maxdepth
        while depth != 0 and len(nodes_queue) > 1:
            cur_node = nodes_queue.popleft()
            if cur_node is None:
                nodes_queue.append(None)
                depth -= 1
            elif cur_node.node_id not in visited_nids:
                visited_nids.append(cur_node.node_id)
                if not reverse:
                    n_nodes = self.succ(cur_node, condition)
                else:
                    n_nodes = self.prev(cur_node, condition)
                nodes_queue.extend(n_nodes)
                if root.node_id != cur_node.node_id:
                    yield cur_node

    def descendants(
        self,
        src: _GenericNode,
        condition: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return the descendants of src in BFS order, src excluded.

        Args:
            src: Source node
            condition: Edge condition filter

        Yields:
            Descendant nodes in BFS order
        """
        return self.__bfs_search(src, condition, reverse=False)

    def ancestors(
        self,
        src: _GenericNode,
        condition: _EdgeCondition[_GenericEdge] = _always_true,
    ) -> Iterable[_GenericNode]:
        """Return the ancestors of src in BFS order, src excluded.

        Args:
            src: Source node
            condition: Edge condition filter

        Yields:
            Ancestor nodes in BFS order
        """
        return self.__bfs_search(src, condition, reverse=True)
