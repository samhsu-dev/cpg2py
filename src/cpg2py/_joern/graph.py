"""Graph querier of a CPG read from a Joern graph file format, and its
loader."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Callable

from .._abc import GraphQuerier, Storage
from .._formats import GraphFormat, JoernSchema
from .._formats.schema import schema_or_bundled
from .._loaders import load_storage, save_flatgraph
from .edge import JoernEdge
from .node import JoernNode

_CALL = "CALL"
_METHOD = "METHOD"


def _is_call_edge(edge: JoernEdge) -> bool:
    return edge.edge_type == _CALL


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
        """Initialize over storage with the Joern schema that save
        checks and writes with; None takes the bundled schema."""
        super().__init__(storage)
        self.__schema = schema_or_bundled(schema)

    @property
    def schema(self) -> JoernSchema:
        """The Joern schema this graph querier was created with."""
        return self.__schema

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
        """Return the METHOD nodes the call site may invoke."""
        return self.successors(call, _is_call_edge)

    def callers(self, method: JoernNode) -> Iterable[JoernNode]:
        """Return the CALL nodes that may invoke the method."""
        return self.predecessors(method, _is_call_edge)

    def add_call_edge(self, call: JoernNode, method: JoernNode) -> JoernEdge:
        """Add the CALL edge from a call site to a method.

        Adds (call, method, "CALL", 0) unless a CALL edge from call to
        method exists under any edge key; then it adds nothing.

        Returns:
            The CALL edge between them.

        Raises:
            ValueError: If call is not labelled CALL or method is not
                labelled METHOD.
        """
        if call.label != _CALL:
            raise ValueError(
                f"node '{call.node_id}' has label {call.label!r}, not '{_CALL}'"
            )
        if method.label != _METHOD:
            raise ValueError(
                f"node '{method.node_id}' has label {method.label!r}, not '{_METHOD}'"
            )
        # Bounded by the outgoing edges of one call site.
        for src, dst, etype, key in self.storage.out_edges(call.node_id):
            if dst == method.node_id and etype == _CALL:
                return self.edge(src, dst, etype, key)
        added = self.storage.add_edge(call.node_id, method.node_id, _CALL, key=0)
        return self.edge(*added)

    def save(self, path: Path | str) -> dict[str, str]:
        """Write the storage as a flatgraph file that Joern 4 loads,
        checked and written with the schema of this graph querier.

        Returns:
            The map from each node identifier that changed to its new
            identifier.

        Raises:
            SchemaError: If the storage fails the Joern schema check;
                nothing is written.
            OSError: If the file cannot be written.
        """
        return save_flatgraph(self.storage, path, schema=self.schema)


def load_joern_graph(
    path: Path | str,
    format: GraphFormat | str | None = None,
    *,
    schema: JoernSchema | None = None,
) -> JoernGraph:
    """Load a Joern graph file into a JoernGraph.

    Args:
        path: The graph file or folder.
        format: Its graph file format, or None to detect it.
        schema: The Joern schema the file is read with and the
            JoernGraph keeps; None takes the bundled schema.

    Raises:
        FormatError: If the format is not detected or the file breaks
            its layout.
        ValueError: If format names no GraphFormat; or for a JSON file
            or a phpjoern CSV pair, in the cases load_storage lists.
        KeyError: For a JSON file, in the cases load_storage lists.
        OSError: If the path cannot be read.
    """
    return JoernGraph(load_storage(path, format, schema=schema), schema=schema)
