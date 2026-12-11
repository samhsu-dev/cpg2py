"""Reader of a neo4jcsv folder (joern-export --format neo4jcsv).

Also holds what the neo4jcsv, GraphML and GraphSON readers share:
NodeTable with the node property rule, the value decoders and the
edge property name.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Callable

from .._abc.base import GraphBase, GraphBuilder
from .._exceptions import FormatError
from .schema import JoernSchema, PropertyType, Quantity

UNKNOWN_EDGE_PROPERTY = "PROPERTY"

_LIST_SEPARATOR = ";"
_HEADER_SUFFIX = "_header.csv"
_DATA_SUFFIX = "_data.csv"


class NodeTable:
    """Nodes of one export file in file order, each property held as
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
            FormatError: If a single-valued property holds more than
                one value.
        """
        for name, held in values.items():
            spec = self.schema.property(label, name)
            if spec is None:
                if len(held) > 1:
                    self.__lists.add(name)
            elif spec.quantity is not Quantity.MULTI and len(held) > 1:
                raise FormatError(
                    self.path, f"node {nid}: {label}.{name} holds {len(held)} values"
                )
        self.__nodes.append((nid, label, values))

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
                    as_list = spec.quantity is Quantity.MULTI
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


class _Column:
    """One property column of a header: name, decoder, list flag."""

    def __init__(self, path: str, spec: str) -> None:
        name, _, ctype = spec.partition(":")
        is_list = ctype.endswith("[]")
        base = ctype[:-2] if is_list else ctype
        decode = DECODERS.get(base or "string")
        if decode is None:
            raise FormatError(path, f"column {spec!r}: unknown type {ctype!r}")
        self.name = name
        self.decode = decode
        self.is_list = is_list

    def values(self, cell: str) -> list[Any]:
        """The values of a non-empty cell."""
        cells = cell.split(_LIST_SEPARATOR) if self.is_list else [cell]
        return [self.decode(c) for c in cells]


class _File:
    """A header file and its data file."""

    def __init__(self, header: Path) -> None:
        self.header = str(header)
        stem = header.name[: -len(_HEADER_SUFFIX)]
        self.data = header.with_name(stem + _DATA_SUFFIX)
        with open(header, newline="", encoding="utf-8") as file:
            self.columns = next(csv.reader(file), [])
        if not self.data.is_file():
            raise FormatError(str(self.data), "data file of the header is missing")

    def position(self, column: str) -> int:
        if column not in self.columns:
            raise FormatError(self.header, f"header lacks column {column}")
        return self.columns.index(column)

    def properties(self, special: tuple[str, ...]) -> list[tuple[int, _Column]]:
        """The property columns: those not in special."""
        return [
            (i, _Column(self.header, spec))
            for i, spec in enumerate(self.columns)
            if spec not in special
        ]

    def rows(self) -> list[tuple[int, list[str]]]:
        """The data rows with their line numbers; FormatError for a row
        whose length differs from the header."""
        path = str(self.data)
        with open(self.data, newline="", encoding="utf-8") as file:
            rows = list(enumerate(csv.reader(file), 1))
        for line, row in rows:
            if len(row) != len(self.columns):
                raise FormatError(
                    path, f"row {line}: {len(row)} cells, {len(self.columns)} columns"
                )
        return rows


def _read_nodes(header: Path, table: NodeTable, schema: JoernSchema) -> None:
    file = _File(header)
    special = (":ID", ":LABEL")
    at_id, at_label = (file.position(c) for c in special)
    columns = file.properties(special)
    path = str(file.data)
    for line, row in file.rows():
        nid, label = row[at_id], row[at_label]
        values: dict[str, list[Any]] = {}
        for i, column in columns:
            cell = row[i]
            if cell:
                try:
                    values[column.name] = column.values(cell)
                except ValueError as error:
                    raise FormatError(path, f"row {line}: {error}") from None
                continue
            spec = schema.property(label, column.name)
            default = schema.default(column.name)
            if (
                spec is not None
                and spec.quantity is Quantity.ONE
                and default is not None
            ):
                values[column.name] = [default]
        table.add(nid, label, values)


def _read_edges(header: Path, builder: GraphBuilder, schema: JoernSchema) -> None:
    file = _File(header)
    special = (":START_ID", ":END_ID", ":TYPE")
    at_src, at_dst, at_type = (file.position(c) for c in special)
    columns = file.properties(special)
    if len(columns) > 1:
        raise FormatError(file.header, f"{len(columns)} edge property columns")
    path = str(file.data)
    for line, row in file.rows():
        etype = row[at_type]
        props: dict[str, Any] = {}
        for i, column in columns:
            # Joern writes the edge property of every edge of its edge
            # type, so an empty string cell is the empty string.
            if not row[i] and column.decode is not str:
                continue
            try:
                props[edge_property_name(schema, etype)] = column.decode(row[i])
            except ValueError as error:
                raise FormatError(path, f"row {line}: {error}") from None
        add_edge(builder, path, row[at_src], row[at_dst], etype, props)


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a neo4jcsv folder into a base layer.

    Nodes come from the node files, then edges from the edge files,
    each in file name order; the cypher files are not read.

    Raises:
        FormatError: If a file breaks the neo4jcsv layout; names the
            file and the broken element.
        OSError: If a file cannot be read.
    """
    folder = Path(path)
    table = NodeTable(str(folder), schema)
    for header in sorted(folder.glob("nodes_*" + _HEADER_SUFFIX)):
        _read_nodes(header, table, schema)
    builder = table.builder()
    for header in sorted(folder.glob("edges_*" + _HEADER_SUFFIX)):
        _read_edges(header, builder, schema)
    return builder.freeze()
