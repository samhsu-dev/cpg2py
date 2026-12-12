"""What the neo4jcsv, GraphML, GraphSON and OverflowDB readers share:
NodeTable with the node property rule, the edge property name and the
edge check; and the value decoders of the first three."""

from __future__ import annotations

from typing import Any, Callable

from .._abc.base import GraphBuilder
from .._exceptions import FormatError
from .schema import JoernSchema, PropertyQuantity, PropertyType

UNKNOWN_EDGE_PROPERTY = "PROPERTY"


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
            props: dict[str, Any] = {"label": label}
            for name, held in values.items():
                spec = self.schema.property(label, name)
                if spec is not None and spec.type is PropertyType.REF:
                    held = [str(v) for v in held]
                if spec is not None:
                    as_list = spec.quantity is PropertyQuantity.MULTI
                else:
                    as_list = name in self.__lists
                if as_list:
                    props[name] = held
                elif held:
                    props[name] = held[0]
            builder.add_node(nid, props)
        return builder


def add_edge(
    builder: GraphBuilder,
    path: str,
    src: str,
    dst: str,
    etype: str,
    props: dict[str, Any],
) -> None:
    """Add an edge, raising FormatError when an end names no node."""
    try:
        builder.add_edge(src, dst, etype, props)
    except KeyError as error:
        raise FormatError(
            path, f"{etype} edge {src} -> {dst}: no node {error}"
        ) from None


def edge_property_name(schema: JoernSchema, etype: str) -> str:
    """The key of the edge property of etype: the schema name, or
    PROPERTY for an edge type the schema lacks."""
    return schema.edge_property(etype) or UNKNOWN_EDGE_PROPERTY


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
