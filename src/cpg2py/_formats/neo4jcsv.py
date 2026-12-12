"""Reader of a neo4jcsv folder (joern-export --format neo4jcsv)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Callable

from .._abc.base import GraphBase, GraphBuilder
from .._exceptions import FormatError
from ._export import DECODERS, FileEdges, NodeTable, edge_property_name
from .schema import JoernSchema

_LIST_SEPARATOR = ";"
_HEADER_SUFFIX = "_header.csv"
_DATA_SUFFIX = "_data.csv"


@dataclass(frozen=True)
class _Column:
    """One property column of a header: name, decoder, list flag."""

    name: str
    decode: Callable[[str], Any]
    is_list: bool

    def values(self, cell: str) -> list[Any]:
        """The values of a non-empty cell."""
        cells = cell.split(_LIST_SEPARATOR) if self.is_list else [cell]
        return [self.decode(c) for c in cells]


def _column(path: str, spec: str) -> _Column:
    """Return the property column that the header cell spec of the
    header file path declares; FormatError for an unknown type."""
    name, _, ctype = spec.partition(":")
    is_list = ctype.endswith("[]")
    base = ctype[:-2] if is_list else ctype
    decode = DECODERS.get(base or "string")
    if decode is None:
        raise FormatError(path, f"column {spec!r}: unknown type {ctype!r}")
    return _Column(name, decode, is_list)


@dataclass(frozen=True)
class _HeaderFile:
    """A header file, its data file and the cells of its header row."""

    header: str
    data: Path
    columns: list[str]

    def position(self, column: str) -> int:
        if column not in self.columns:
            raise FormatError(self.header, f"header lacks column {column}")
        return self.columns.index(column)

    def properties(self, special: tuple[str, ...]) -> list[tuple[int, _Column]]:
        """The property columns: those not in special."""
        return [
            (i, _column(self.header, spec))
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


def _header_file(header: Path) -> _HeaderFile:
    """Read the header row of a header file; FormatError when its data
    file is missing."""
    stem = header.name[: -len(_HEADER_SUFFIX)]
    data = header.with_name(stem + _DATA_SUFFIX)
    with open(header, newline="", encoding="utf-8") as file:
        columns = next(csv.reader(file), [])
    if not data.is_file():
        raise FormatError(str(data), "data file of the header is missing")
    return _HeaderFile(str(header), data, columns)


def _read_nodes(header: Path, table: NodeTable) -> None:
    file = _header_file(header)
    special = (":ID", ":LABEL")
    at_id, at_label = (file.position(c) for c in special)
    columns = file.properties(special)
    path = str(file.data)
    for line, row in file.rows():
        nid, label = row[at_id], row[at_label]
        try:
            values = _node_values(row, columns, partial(table.default, label))
        except ValueError as error:
            raise FormatError(path, f"row {line}: {error}") from error
        table.add(nid, label, values)


def _node_values(
    row: list[str],
    columns: list[tuple[int, _Column]],
    default: Callable[[str], Any],
) -> dict[str, list[Any]]:
    """Return the values of each property column of a node row; an
    empty cell takes the value default gives for the column name
    unless that is None. ValueError for a cell its column type cannot
    decode."""
    values: dict[str, list[Any]] = {}
    for i, column in columns:
        if row[i]:
            values[column.name] = column.values(row[i])
            continue
        value = default(column.name)
        if value is not None:
            values[column.name] = [value]
    return values


def _read_edges(header: Path, builder: GraphBuilder, schema: JoernSchema) -> None:
    file = _header_file(header)
    special = (":START_ID", ":END_ID", ":TYPE")
    at_src, at_dst, at_type = (file.position(c) for c in special)
    columns = file.properties(special)
    if len(columns) > 1:
        raise FormatError(file.header, f"{len(columns)} edge property columns")
    path = str(file.data)
    file_edges = FileEdges(builder, path)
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
                raise FormatError(path, f"row {line}: {error}") from error
        file_edges.add_edge(row[at_src], row[at_dst], etype, props)


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a neo4jcsv folder into a base layer.

    Nodes come from the node files, then edges from the edge files,
    each in file name order; the cypher files are not read.

    Raises:
        FormatError: If a file breaks the neo4jcsv layout; names the
            file and the broken element.
        OSError: If a file cannot be read.
    """
    table = NodeTable(str(path), schema)
    for header in sorted(path.glob("nodes_*" + _HEADER_SUFFIX)):
        _read_nodes(header, table)
    builder = table.builder()
    for header in sorted(path.glob("edges_*" + _HEADER_SUFFIX)):
        _read_edges(header, builder, schema)
    # No edge key and no incoming order is recorded, so freeze raises
    # nothing.
    return builder.freeze()
