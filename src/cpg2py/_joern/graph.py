"""Graph querier for a CPG and its loader.

The CPG is read from a Joern graph file format.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from .._abc import GraphQuerier, Storage
from .._formats import GraphFormat, JoernSchema
from .._formats.schema import schema_or_bundled
from .._loaders import load_storage, save_flatgraph
from .edge import JoernEdge
from .node import JoernNode

# The edge type and node label CALL and the node label METHOD of the
# Joern schema.
_CALL = "CALL"
_METHOD = "METHOD"


def _is_call_edge(edge: JoernEdge) -> bool:
    return edge.edge_type == _CALL


def _each_once(nodes: Iterable[JoernNode]) -> Iterable[JoernNode]:
    # Yields each node at its first occurrence, lazily.
    seen: set[str] = set()
    for node in nodes:
        if node.node_id not in seen:
            seen.add(node.node_id)
            yield node


def _check_label(node: JoernNode, label: str) -> None:
    if node.label != label:
        raise ValueError(
            f"node '{node.node_id}' has label {node.label!r}, not '{label}'"
        )


class JoernGraph(GraphQuerier[JoernNode, JoernEdge]):
    """Graph querier over a CPG read from a Joern graph file format.

    Selects nodes by node label, follows and adds CALL edges, and saves
    the storage as a flatgraph file. Every query returns JoernNode and
    JoernEdge instances.

    Attributes:
        EdgeCondition: Edge predicate type, Callable[[JoernEdge], bool].
    """

    EdgeCondition = Callable[[JoernEdge], bool]

    def __init__(self, storage: Storage, *, schema: JoernSchema | None = None) -> None:
        """Initialize the graph querier over storage.

        Use the Joern schema that save checks and writes with. None
        selects the bundled schema.
        """
        super().__init__(storage)
        self._schema = schema_or_bundled(schema)

    @property
    def schema(self) -> JoernSchema:
        """The Joern schema this graph querier was created with."""
        return self._schema

    def node(self, node_id: str) -> JoernNode:
        """Return a node by its identifier.

        Raises:
            NodeNotFoundError: If the node is absent.
        """
        return JoernNode(self.storage, node_id)

    def edge(self, source: str, target: str, edge_type: str, key: int = 0) -> JoernEdge:
        """Return an edge by its source, target, edge type and edge key.

        Raises:
            EdgeNotFoundError: If the edge is absent.
        """
        return JoernEdge(self.storage, source, target, edge_type, key)

    def nodes_by_label(self, label: str) -> Iterable[JoernNode]:
        """Return the nodes of a node label in storage order."""
        return self.nodes(lambda node: node.label == label)

    def calls(self) -> Iterable[JoernNode]:
        """Return the call sites, the nodes of node label CALL."""
        return self.nodes_by_label(_CALL)

    def methods(self) -> Iterable[JoernNode]:
        """Return the nodes of node label METHOD."""
        return self.nodes_by_label(_METHOD)

    def callees(self, call: JoernNode) -> Iterable[JoernNode]:
        """Return the nodes the call site may invoke.

        Include each target of its CALL edges once.

        Raises:
            ValueError: If call belongs to another storage.
        """
        self._check_storage(call, "call")
        return _each_once(self._successors(call.node_id, _is_call_edge))

    def callers(self, method: JoernNode) -> Iterable[JoernNode]:
        """Return the nodes that may invoke the method.

        Include each source of its CALL edges once.

        Raises:
            ValueError: If method belongs to another storage.
        """
        self._check_storage(method, "method")
        return _each_once(self._predecessors(method.node_id, _is_call_edge))

    def add_call_edge(self, call: JoernNode, method: JoernNode) -> JoernEdge:
        """Add the CALL edge from a call site to a method.

        Adds (call, method, "CALL", 0) unless a CALL edge from call to
        method exists under any edge key; then it adds nothing.

        Returns:
            The added edge, or the existing CALL edge between them with
            the smallest edge key.

        Raises:
            ValueError: If call or method is a node querier of another
                storage, call is not labelled CALL or method is not
                labelled METHOD.
        """
        self._check_storage(call, "call")
        self._check_storage(method, "method")
        _check_label(call, _CALL)
        _check_label(method, _METHOD)
        source, target = call.node_id, method.node_id
        # Bounded by the outgoing edges of one call site.
        keys = [
            key
            for _, dst, etype, key in self.storage.out_edges(source)
            if dst == target and etype == _CALL
        ]
        if keys:
            return self.edge(source, target, _CALL, min(keys))
        return self.edge(*self.storage.add_edge(source, target, _CALL, key=0))

    def save(self, path: Path | str) -> dict[str, str]:
        """Write the storage as a flatgraph file that Joern 4 loads.

        Use the schema of this graph querier to check and write the
        storage.

        Returns:
            The map from each node identifier that changed to its new
            identifier.

        Raises:
            ValueError: For invalid integer text in a schema default.
            SchemaError: If the storage fails the Joern schema check;
                nothing is written.
            OSError: If the file cannot be written.
        """
        return save_flatgraph(self.storage, path, schema=self.schema)


def load_joern_graph(
    path: Path | str,
    graph_format: GraphFormat | str | None = None,
    *,
    schema: JoernSchema | None = None,
) -> JoernGraph:
    """Load a Joern graph file into a JoernGraph.

    Args:
        path: The graph file or folder.
        graph_format: Its graph file format, or None to detect it.
        schema: The Joern schema the file is read with and the
            JoernGraph keeps; None takes the bundled schema.

    Raises:
        FormatError: If the format is not detected or the file breaks
            its layout; it is a ValueError.
        ValueError: If graph_format names no GraphFormat.
        OSError: If the path cannot be read.
    """
    storage = load_storage(path, graph_format, schema=schema)
    return JoernGraph(storage, schema=schema)
