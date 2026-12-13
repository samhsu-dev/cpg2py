"""Reader of a neo4jcsv folder (joern-export --format neo4jcsv)."""

from __future__ import annotations

import csv
import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import partial
from pathlib import Path
from typing import Any

from .._abc.base import GraphBase, GraphBuilder
from .._csv_cells import LongCells
from .._exceptions import FormatError
from ._export import DECODERS, FileEdges, NodeTable, edge_property_name
from .schema import JoernSchema

# As joern-export writes a neo4jcsv folder: the separator of the values
# of a list cell and the endings of the header and data file names.
_LIST_SEPARATOR = ";"
_HEADER_SUFFIX = "_header.csv"
_DATA_SUFFIX = "_data.csv"


@dataclass(frozen=True)
class _Column:
    """One property column of a header: name, decoder, list flag."""

    name: str
    decode: Callable[[str], Any]
    is_list: bool

    @classmethod
    def from_spec(cls, path: str, spec: str) -> _Column:
        """Return the property column declared by header cell spec.

        The header file is path. Raise FormatError for an unknown type.
        """
        name, _, ctype = spec.partition(":")
        is_list = ctype.endswith("[]")
        base = ctype[:-2] if is_list else ctype
        decode = DECODERS.get(base or "string")
        if decode is None:
            raise FormatError(path, f"column {spec!r}: unknown type {ctype!r}")
        return cls(name, decode, is_list)

    def values(self, cell: str) -> list[Any]:
        """The values of a non-empty cell."""
        cells = cell.split(_LIST_SEPARATOR) if self.is_list else [cell]
        return [self.decode(c) for c in cells]


@dataclass(frozen=True)
class _HeaderFile:
    """A header file, its data file and the cells of its header row."""

    header: str
    data: Path
    columns: tuple[str, ...]

    @classmethod
    def from_header_row(cls, header: Path, row: Iterable[str]) -> _HeaderFile:
        """Return the header file at header, whose header row is row."""
        stem = header.name[: -len(_HEADER_SUFFIX)]
        return cls(str(header), header.with_name(stem + _DATA_SUFFIX), tuple(row))

    def position(self, column: str) -> int:
        """Return the index of column in the header row.

        Raise FormatError if the header lacks it.
        """
        if column not in self.columns:
            raise FormatError(self.header, f"header lacks column {column}")
        return self.columns.index(column)

    def properties(self, special: tuple[str, ...]) -> list[tuple[int, _Column]]:
        """The property columns: those not in special."""
        return [
            (i, _Column.from_spec(self.header, spec))
            for i, spec in enumerate(self.columns)
            if spec not in special
        ]


def _read_header(header: Path) -> _HeaderFile:
    """Read the header row of a header file.

    Raise FormatError if its data file is missing.
    """
    with LongCells(), open(header, newline="", encoding="utf-8") as opened:
        file = _HeaderFile.from_header_row(header, next(csv.reader(opened), []))
    if not file.data.is_file():
        raise FormatError(str(file.data), "data file of the header is missing")
    return file


def _read_rows(file: _HeaderFile) -> list[tuple[int, list[str]]]:
    """Read the data rows of file with their line numbers.

    Raise FormatError for a row whose length differs from the header.
    """
    with LongCells(), open(file.data, newline="", encoding="utf-8") as opened:
        rows = list(enumerate(csv.reader(opened), 1))
    for line, row in rows:
        if len(row) != len(file.columns):
            raise FormatError(
                str(file.data),
                f"row {line}: {len(row)} cells, {len(file.columns)} columns",
            )
    return rows


def _read_nodes(header: Path, table: NodeTable) -> None:
    file = _read_header(header)
    special = (":ID", ":LABEL")
    at_id, at_label = (file.position(c) for c in special)
    columns = file.properties(special)
    path = str(file.data)
    for line, row in _read_rows(file):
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
    """Return the values of each property column of a node row.

    For an empty cell, use the value default gives for the column name
    unless it is None. Raise ValueError for a cell its column type
    cannot decode.
    """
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
    file = _read_header(header)
    special = (":START_ID", ":END_ID", ":TYPE")
    at_src, at_dst, at_type = (file.position(c) for c in special)
    columns = file.properties(special)
    if len(columns) > 1:
        raise FormatError(file.header, f"{len(columns)} edge property columns")
    file_edges = FileEdges(builder, str(file.data))
    for line, row in _read_rows(file):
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
                raise FormatError(str(file.data), f"row {line}: {error}") from error
        file_edges.add_edge(row[at_src], row[at_dst], etype, props)


def _header_names(names: list[str], prefix: str) -> list[str]:
    """The names of the header files whose name starts with prefix."""
    pattern = prefix + "*" + _HEADER_SUFFIX
    return [name for name in names if fnmatchcase(name, pattern)]


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a neo4jcsv folder into a base layer.

    Nodes come from the node files, then edges from the edge files,
    each in file name order; the cypher files are not read.

    Raises:
        FormatError: If the folder holds no node header file, or a
            file breaks the neo4jcsv layout; names the folder or the
            file and the broken element.
        OSError: If path is no folder that can be listed, or a file
            cannot be read.
    """
    names = sorted(os.listdir(path))
    table = NodeTable(str(path), schema)
    node_headers = _header_names(names, "nodes_")
    if not node_headers:
        raise FormatError(str(path), "no file named nodes_<label>_header.csv")
    for name in node_headers:
        _read_nodes(path / name, table)
    builder = table.builder()
    for name in _header_names(names, "edges_"):
        _read_edges(path / name, builder, schema)
    # No edge key and no incoming order is recorded, so freeze raises
    # nothing.
    return builder.freeze()
