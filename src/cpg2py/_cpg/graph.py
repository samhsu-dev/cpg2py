"""Graph querier for a code property graph.

The graph is read from a phpjoern CSV pair.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from .._abc import GraphQuerier
from .._abc.graph import always_true
from .._exceptions import TopFileNotFoundError
from .edge import CpgEdge
from .node import CpgNode

# Edge types, the node type of a file and the flag of a top file as
# phpjoern writes them into a CSV pair.
_PARENT_OF = "PARENT_OF"
_FLOWS_TO = "FLOWS_TO"
_TOP_FILE_EDGE_TYPES = (_PARENT_OF, "ENTRY", "EXIT")
_FILE_TYPE = "File"
_TOP_FILE_FLAG = "TOPLEVEL_FILE"


def _leads_to_top_file(edge: CpgEdge) -> bool:
    return edge.edge_type in _TOP_FILE_EDGE_TYPES


class CpgGraph(GraphQuerier[CpgNode, CpgEdge]):
    """A graph querier for a code property graph (CPG).

    The graph is read from a phpjoern CSV pair.

    Every query returns CpgNode and CpgEdge instances.

    Attributes:
        EdgeCondition: Edge predicate type, Callable[[CpgEdge], bool].
    """

    EdgeCondition = Callable[[CpgEdge], bool]

    def node(self, node_id: str) -> CpgNode:
        """Return a node by its identifier.

        Args:
            node_id: Node identifier to look up

        Returns:
            The node

        Raises:
            NodeNotFoundError: If the node is absent
        """
        return CpgNode(self.storage, node_id)

    def edge(self, source: str, target: str, edge_type: str, key: int = 0) -> CpgEdge:
        """Return an edge by its source, target, edge type and edge key.

        Args:
            source: Source node identifier
            target: Target node identifier
            edge_type: Edge type
            key: Edge key

        Returns:
            The edge

        Raises:
            EdgeNotFoundError: If the edge is absent
        """
        return CpgEdge(self.storage, source, target, edge_type, key)

    def top_file_node(self, node: CpgNode) -> CpgNode:
        """Find the top file node of a node.

        The depth-first search reads the storage at each call and keeps
        no result between calls. It visits each node once.

        Args:
            node: Node to start from

        Returns:
            Top file node

        Raises:
            ValueError: If node is a node querier of another storage
            NodeNotFoundError: If node is not in the storage
            TopFileNotFoundError: If the search reaches no top file node
        """
        self._check_storage(node, "node")
        visited: set[str] = set()
        stack = [self.node(node.node_id)]
        while stack:
            current = stack.pop()
            if current.node_id in visited:
                continue
            visited.add(current.node_id)
            if current.type == _FILE_TYPE or _TOP_FILE_FLAG in current.flags:
                return current
            above = list(self._predecessors(current.node_id, _leads_to_top_file))
            # Reversed, so the first predecessor is searched first.
            stack.extend(reversed(above))
        raise TopFileNotFoundError(node.node_id)

    def children(
        self, node: CpgNode, where: EdgeCondition = always_true
    ) -> Iterable[CpgNode]:
        """Return child nodes connected via PARENT_OF edges.

        Args:
            node: Parent node
            where: Additional edge condition filter

        Returns:
            Iterable of child nodes

        Raises:
            ValueError: If node belongs to another storage.
        """
        return super().successors(
            node, lambda e: e.edge_type == _PARENT_OF and where(e)
        )

    def parents(
        self, node: CpgNode, where: EdgeCondition = always_true
    ) -> Iterable[CpgNode]:
        """Return parent nodes connected via PARENT_OF edges.

        Args:
            node: Child node
            where: Additional edge condition filter

        Returns:
            Iterable of parent nodes

        Raises:
            ValueError: If node belongs to another storage.
        """
        return super().predecessors(
            node, lambda e: e.edge_type == _PARENT_OF and where(e)
        )

    def flows_to(
        self, node: CpgNode, where: EdgeCondition = always_true
    ) -> Iterable[CpgNode]:
        """Return successor nodes connected via FLOWS_TO edges.

        Args:
            node: Node a value flows from
            where: Additional edge condition filter

        Returns:
            Iterable of flow successor nodes

        Raises:
            ValueError: If node belongs to another storage.
        """
        return super().successors(node, lambda e: e.edge_type == _FLOWS_TO and where(e))

    def flows_from(
        self, node: CpgNode, where: EdgeCondition = always_true
    ) -> Iterable[CpgNode]:
        """Return predecessor nodes connected via FLOWS_TO edges.

        Args:
            node: Node a value flows to
            where: Additional edge condition filter

        Returns:
            Iterable of flow predecessor nodes

        Raises:
            ValueError: If node belongs to another storage.
        """
        return super().predecessors(
            node, lambda e: e.edge_type == _FLOWS_TO and where(e)
        )
