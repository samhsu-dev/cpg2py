"""Shared code for graph file readers.

The neo4jcsv, GraphML, GraphSON and OverflowDB readers share NodeTable
with the node property rule, the edge property name and FileEdges, which
raises GraphBuilder errors as FormatError. The first three also share
value decoders. The GraphML and GraphSON readers share the single edge
property rule. The flatgraph reader shares the edge property name,
FileEdges.freeze and Malformed.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from .._abc.base import GraphBase, GraphBuilder
from .._decimal import file_int
from .._exceptions import FormatError
from ._conversion import ErrorConversion
from .schema import JoernSchema, PropertyQuantity, PropertyType

# Key of the edge property of an edge type for which the schema names
# none (design-formats.md, readers).
UNKNOWN_EDGE_PROPERTY = "PROPERTY"


class Malformed(ErrorConversion):
    """A context manager for errors while reading element.

    For a missing key or a value of the wrong type in its block, it
    raises a FormatError naming path and element. A FormatError raised
    in the block is a ValueError and passes through unchanged.

    Attributes:
        index: Set by a block that reads the items of element one by
            one to the index of the item it reads; the error then names
            element and this index.
    """

    def __init__(self, path: str, element: str) -> None:
        self._path = path
        self._element = element
        self.index: int | None = None

    def converted(self, error: Exception) -> Exception | None:
        """Return the FormatError for error.

        Return None if error is already a FormatError.
        """
        if isinstance(error, FormatError):
            return None
        element = self._element
        if self.index is not None:
            element = f"{element} {self.index}"
        return FormatError(self._path, f"malformed {element}: {error!r}")


class NodeTable:
    """The nodes of one graph file in read order.

    Each property stays a list of its values until every node is read.
    Whether a property the schema lacks becomes a list depends on every
    node of the file (model.md, shared rules for Joern graph file
    formats).
    """

    def __init__(self, path: str, schema: JoernSchema) -> None:
        self.path = path
        self.schema = schema
        self._nodes: list[tuple[str, str, dict[str, list[Any]]]] = []
        # Properties the schema lacks that some node holds more than
        # one value of.
        self._lists: set[str] = set()

    def add(self, nid: str, label: str, values: dict[str, list[Any]]) -> None:
        """Record a node with the values of each of its properties.

        Raises:
            FormatError: If a property whose property quantity is not
                MULTI holds more than one value.
        """
        for name, held in values.items():
            spec = self.schema.property(label, name)
            if spec is None:
                if len(held) > 1:
                    self._lists.add(name)
            elif spec.quantity is not PropertyQuantity.MULTI and len(held) > 1:
                raise FormatError(
                    self.path, f"node {nid}: {label}.{name} holds {len(held)} values"
                )
        self._nodes.append((nid, label, values))

    def default(self, label: str, name: str) -> Any:
        """Return the default for a node of label lacking property name.

        Use the schema default for property quantity ONE and None
        otherwise (model.md, neo4jcsv and OverflowDB rules).
        """
        spec = self.schema.property(label, name)
        if spec is None or spec.quantity is not PropertyQuantity.ONE:
            return None
        return self.schema.default(name)

    def builder(self) -> GraphBuilder:
        """Return a GraphBuilder holding every recorded node."""
        builder = GraphBuilder()
        for nid, label, values in self._nodes:
            builder.add_node(nid, self._properties(label, values))
        return builder

    def _properties(self, label: str, values: dict[str, list[Any]]) -> dict[str, Any]:
        """Return the node properties of a node of label.

        Use a list if the property quantity allows several values or
        some node of the file holds several. Otherwise use the one value
        held.
        """
        props: dict[str, Any] = {"label": label}
        for name, held in values.items():
            spec = self.schema.property(label, name)
            if spec is None:
                as_list = name in self._lists
            else:
                as_list = spec.quantity is PropertyQuantity.MULTI
                if spec.type is PropertyType.REF:
                    held = [str(v) for v in held]
            if as_list:
                props[name] = held
            elif held:
                props[name] = held[0]
        return props


class FileEdges:
    """A recorder for the edges of one graph file.

    It records edges in a GraphBuilder and raises each builder error as
    a FormatError naming the file.
    """

    def __init__(self, builder: GraphBuilder, path: str) -> None:
        self._builder = builder
        self._path = path

    def add_edge(
        self, src: str, dst: str, etype: str, props: Mapping[str, Any]
    ) -> None:
        """Record an edge.

        Raises:
            FormatError: If src or dst names no node.
        """
        try:
            self._builder.add_edge(src, dst, etype, props)
        except KeyError as error:
            raise FormatError(
                self._path, f"{etype} edge {src} -> {dst}: no node {error}"
            ) from error

    def add_in_edges(self, groups: Iterable[tuple[str, str, Iterable[str]]]) -> None:
        """Record the next incoming edges for each group.

        For each (dst, etype, srcs) in groups, the edges of dst have
        edge type etype and follow the order of srcs.

        Raises:
            FormatError: If dst or a source names no node.
        """
        add_in_edges = self._builder.add_in_edges
        for dst, etype, srcs in groups:
            try:
                add_in_edges(dst, etype, srcs)
            except KeyError as error:
                raise FormatError(
                    self._path,
                    f"incoming {etype} edge {error.args[0]} -> {dst}: no node",
                ) from error

    def freeze(self) -> GraphBase:
        """Create the GraphBase of the builder.

        Raises:
            FormatError: If add_in_edges named more edges from a source
                of an edge type than its target has.
        """
        try:
            return self._builder.freeze()
        except ValueError as error:
            raise FormatError(self._path, str(error)) from error


def edge_property_name(schema: JoernSchema, etype: str) -> str:
    """Return the edge property key for etype.

    Use the name the schema gives or PROPERTY if the schema lacks the
    edge type or lists it without an edge property.
    """
    return schema.edge_property(etype) or UNKNOWN_EDGE_PROPERTY


def single_edge_property(
    schema: JoernSchema, etype: str, values: Sequence[Any]
) -> dict[str, Any]:
    """Return the edge properties of an edge of etype.

    For the file entry values, return the one value under the key from
    edge_property_name or no property.

    Raises:
        ValueError: If values holds more than one value, since a Joern
            edge has a single edge property.
    """
    if len(values) > 1:
        raise ValueError(f"{etype} edge holds {len(values)} edge properties")
    if values:
        return {edge_property_name(schema, etype): values[0]}
    return {}


def _boolean(text: str) -> bool:
    if text == "true":
        return True
    if text == "false":
        return False
    raise ValueError(f"not a boolean: {text!r}")


# Value decoder per type name; neo4jcsv column types and GraphML
# attr.type values use the same names.
DECODERS: dict[str, Callable[[str], Any]] = {
    "string": str,
    "int": file_int,
    "boolean": _boolean,
}
