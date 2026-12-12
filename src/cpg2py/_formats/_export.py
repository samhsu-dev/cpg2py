"""What the neo4jcsv, GraphML, GraphSON and OverflowDB readers share:
NodeTable with the node property rule, the edge property name and
FileEdges, which raises the errors of a GraphBuilder as FormatError;
and the value decoders of the first three. The GraphML and GraphSON
readers share the single edge property rule. The flatgraph reader
shares the edge property name, FileEdges.freeze and Malformed."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from .._abc.base import GraphBase, GraphBuilder
from .._exceptions import FormatError
from .schema import JoernSchema, PropertyQuantity, PropertyType

# Key of the edge property of an edge type for which the schema names
# none (design-formats.md, readers).
UNKNOWN_EDGE_PROPERTY = "PROPERTY"


class Malformed:
    """Context manager that raises a missing key or a value of the
    wrong type that its block meets while it reads element as a
    FormatError naming path and element. A FormatError its block
    raises, which is a ValueError, leaves unchanged.

    Attributes:
        index: Set by a block that reads the items of element one by
            one to the index of the item it reads; the error then names
            element and this index.
    """

    def __init__(self, path: str, element: str) -> None:
        self._path = path
        self._element = element
        self.index: int | None = None

    def __enter__(self) -> Malformed:
        return self

    def __exit__(self, kind: object, error: object, traceback: object) -> None:
        if isinstance(error, FormatError):
            return
        if isinstance(error, (KeyError, TypeError, ValueError, AttributeError)):
            element = self._element
            if self.index is not None:
                element = f"{element} {self.index}"
            raise FormatError(self._path, f"malformed {element}: {error!r}") from error


class NodeTable:
    """Nodes of one graph file in read order, each property held as
    the list of its values until every node is read, since whether a
    property the schema lacks becomes a list depends on every node of
    the file (model.md, shared rules for Joern graph file formats)."""

    def __init__(self, path: str, schema: JoernSchema) -> None:
        self.path = path
        self.schema = schema
        self.__nodes: list[tuple[str, str, dict[str, list[Any]]]] = []
        # Properties the schema lacks that some node holds more than
        # one value of.
        self.__lists: set[str] = set()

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
                    self.__lists.add(name)
            elif spec.quantity is not PropertyQuantity.MULTI and len(held) > 1:
                raise FormatError(
                    self.path, f"node {nid}: {label}.{name} holds {len(held)} values"
                )
        self.__nodes.append((nid, label, values))

    def default(self, label: str, name: str) -> Any:
        """The value a node of label lacking property name takes: the
        schema default when the property quantity of the property is
        ONE, else None (model.md, neo4jcsv and OverflowDB rules)."""
        spec = self.schema.property(label, name)
        if spec is None or spec.quantity is not PropertyQuantity.ONE:
            return None
        return self.schema.default(name)

    def builder(self) -> GraphBuilder:
        """Return a GraphBuilder holding every recorded node."""
        builder = GraphBuilder()
        for nid, label, values in self.__nodes:
            builder.add_node(nid, self.__properties(label, values))
        return builder

    def __properties(self, label: str, values: dict[str, list[Any]]) -> dict[str, Any]:
        """Return the node properties of a node of label: a list for a
        property that holds several values by its property quantity or
        in some node of the file, else the one value held."""
        props: dict[str, Any] = {"label": label}
        for name, held in values.items():
            spec = self.schema.property(label, name)
            if spec is None:
                as_list = name in self.__lists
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
    """Records the edges of one graph file in a GraphBuilder, raising
    each error of the builder as a FormatError that names the file."""

    def __init__(self, builder: GraphBuilder, path: str) -> None:
        self.__builder = builder
        self.__path = path

    def add_edge(
        self, src: str, dst: str, etype: str, props: Mapping[str, Any]
    ) -> None:
        """Record an edge.

        Raises:
            FormatError: If src or dst names no node.
        """
        try:
            self.__builder.add_edge(src, dst, etype, props)
        except KeyError as error:
            raise FormatError(
                self.__path, f"{etype} edge {src} -> {dst}: no node {error}"
            ) from error

    def add_in_edges(self, groups: Iterable[tuple[str, str, Iterable[str]]]) -> None:
        """Record, for each (dst, etype, srcs) of groups, that the next
        incoming edges of dst are edges of etype from srcs, in that
        order.

        Raises:
            FormatError: If dst or a source names no node.
        """
        add_in_edges = self.__builder.add_in_edges
        for dst, etype, srcs in groups:
            try:
                add_in_edges(dst, etype, srcs)
            except KeyError as error:
                raise FormatError(
                    self.__path,
                    f"incoming {etype} edge {error.args[0]} -> {dst}: no node",
                ) from error

    def freeze(self) -> GraphBase:
        """Create the GraphBase of the builder.

        Raises:
            FormatError: If add_in_edges named more edges from a source
                of an edge type than its target has.
        """
        try:
            return self.__builder.freeze()
        except ValueError as error:
            raise FormatError(self.__path, str(error)) from error


def edge_property_name(schema: JoernSchema, etype: str) -> str:
    """The key of the edge property of etype: the name the schema
    gives, or PROPERTY when it gives none, for an edge type the schema
    lacks and for one it lists without an edge property."""
    return schema.edge_property(etype) or UNKNOWN_EDGE_PROPERTY


def single_edge_property(
    schema: JoernSchema, etype: str, values: Sequence[Any]
) -> dict[str, Any]:
    """The edge properties of an edge of etype whose file entry holds
    values: the one value under the key of edge_property_name, or no
    property.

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
    "int": int,
    "boolean": _boolean,
}
