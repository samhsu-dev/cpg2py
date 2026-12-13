"""Graph file formats.

This package provides format detection, readers, the Joern schema and
the flatgraph writer.
"""

from __future__ import annotations

import enum
from collections.abc import Callable
from pathlib import Path

from .._abc.base import GraphBase
from .._exceptions import FormatError
from . import (
    _flatgraph_file,
    flatgraph,
    graphml,
    graphson,
    neo4jcsv,
    overflowdb,
)
from .schema import JoernSchema, PropertyQuantity, PropertySpec, PropertyType

# Bytes of a file that detection reads (design-formats.md,
# detect_format).
_PROBE = 4096
# The two keys of a GraphSON document, each with both quotes.
_GRAPHSON_KEYS = (b'"@value"', b'"@type"')


class GraphFormat(str, enum.Enum):
    """One graph file format."""

    FLATGRAPH = "flatgraph"
    OVERFLOWDB = "overflowdb"
    NEO4J_CSV = "neo4jcsv"
    GRAPHML = "graphml"
    GRAPHSON = "graphson"
    JSON = "json"
    PHPJOERN_CSV = "phpjoern-csv"


_ReadFunction = Callable[[Path, JoernSchema], GraphBase]

# The reader of each Joern graph file format.
_READERS: dict[GraphFormat, _ReadFunction] = {
    GraphFormat.FLATGRAPH: flatgraph.read,
    GraphFormat.OVERFLOWDB: overflowdb.read,
    GraphFormat.NEO4J_CSV: neo4jcsv.read,
    GraphFormat.GRAPHML: graphml.read,
    GraphFormat.GRAPHSON: graphson.read,
}

# The file that holds the graph in a folder joern-export wrote, for
# each format whose reader reads one file.
_EXPORT_FILES = {
    GraphFormat.GRAPHML: "export.xml",
    GraphFormat.GRAPHSON: "export.json",
}


def detect_format(path: Path) -> GraphFormat:
    """Name the graph file format of a file or folder.

    Raises:
        FormatError: If no rule matches.
        OSError: If the path cannot be read.
    """
    path = Path(path)
    if path.is_dir():
        return _detect_folder(path)
    with open(path, "rb") as file:
        head = file.read(_PROBE)
    if head.startswith(_flatgraph_file.MAGIC):
        return GraphFormat.FLATGRAPH
    if head.startswith(overflowdb.MAGIC):
        return GraphFormat.OVERFLOWDB
    text = head.lstrip()
    if text.startswith(b"<") and b"<graphml" in head:
        return GraphFormat.GRAPHML
    if text.startswith(b"{"):
        # The first key of the top-level object decides; text deeper
        # in the object names no format.
        if text[1:].lstrip().startswith(_GRAPHSON_KEYS):
            return GraphFormat.GRAPHSON
        return GraphFormat.JSON
    raise FormatError(str(path), "matches no graph file format")


def _detect_folder(path: Path) -> GraphFormat:
    if (path / "nodes.csv").is_file() and (path / "rels.csv").is_file():
        return GraphFormat.PHPJOERN_CSV
    if any(path.glob("nodes_*_header.csv")):
        return GraphFormat.NEO4J_CSV
    found = [p for p in map(path.joinpath, _EXPORT_FILES.values()) if p.is_file()]
    if len(found) == 1:
        return detect_format(found[0])
    raise FormatError(str(path), "folder matches no graph file format")


def read_graph(path: Path, fmt: GraphFormat | str, schema: JoernSchema) -> GraphBase:
    """Run the reader of fmt, a GraphFormat or its value, on path.

    A folder given as GRAPHML or GRAPHSON is read from the file
    joern-export writes into it, export.xml or export.json.

    Raises:
        FormatError: If fmt has no reader here (load_storage reads JSON
            and the phpjoern CSV pair itself), or the file breaks the
            layout of its format.
        ValueError: If fmt is a str that names no GraphFormat.
        OSError: If the file cannot be read.
    """
    fmt = GraphFormat(fmt)
    reader = _READERS.get(fmt)
    if reader is None:
        raise FormatError(str(path), f"no reader for format '{fmt.value}'")
    path = Path(path)
    name = _EXPORT_FILES.get(fmt)
    if name is not None and path.is_dir():
        path = path / name
    return reader(path, schema)


__all__ = [
    "FormatError",
    "GraphFormat",
    "JoernSchema",
    "PropertyQuantity",
    "PropertySpec",
    "PropertyType",
    "detect_format",
    "read_graph",
]
