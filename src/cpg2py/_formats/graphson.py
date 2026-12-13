"""Reader of a GraphSON 3 file (joern-export --format graphson)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .._abc.base import GraphBase
from .._decimal import file_int
from .._exceptions import FormatError
from ._export import FileEdges, Malformed, NodeTable, single_edge_property
from .schema import JoernSchema

# GraphSON 3 type names: the document, a list and the integer values.
_GRAPH = "tinker:graph"
_LIST = "g:List"
_INTEGERS = ("g:Int32", "g:Int64")


def _value(path: str, typed: Any) -> Any:
    """Convert a GraphSON value to a Python value.

    Convert g:Int32 and g:Int64 to int and keep the JSON type of an
    untyped value.
    """
    if not isinstance(typed, dict):
        return typed
    vtype = typed.get("@type")
    if vtype in _INTEGERS:
        return file_int(typed["@value"])
    raise FormatError(path, f"unsupported typed value {vtype!r}")


def _values(path: str, prop: Any) -> list[Any]:
    """The values of a vertex property, which holds a g:List."""
    held = prop["@value"]
    if isinstance(held, dict) and held.get("@type") == _LIST:
        return [_value(path, v) for v in held["@value"]]
    return [_value(path, held)]


def _lists(path: str, document: Any) -> tuple[list[Any], list[Any]]:
    """Return the vertices and the edges of a GraphSON document."""
    with Malformed(path, "document"):
        if document["@type"] != _GRAPH:
            raise FormatError(
                path, f"document type {document['@type']!r}, not {_GRAPH}"
            )
        graph = document["@value"]
        return list(graph["vertices"]), list(graph["edges"])


def _read(path: str, document: Any, schema: JoernSchema) -> GraphBase:
    vertices, edges = _lists(path, document)
    table = NodeTable(path, schema)
    _add_vertices(table, vertices)
    file_edges = FileEdges(table.builder(), path)
    with Malformed(path, "edge") as reading:
        for index, edge in enumerate(edges):
            reading.index = index
            # The identifier names no edge here; an edge without one
            # breaks the layout.
            if "id" not in edge:
                raise KeyError("id")
            etype = str(edge["label"])
            held = [_value(path, p["@value"]) for p in edge["properties"].values()]
            props = single_edge_property(schema, etype, held)
            src = str(_value(path, edge["outV"]))
            dst = str(_value(path, edge["inV"]))
            file_edges.add_edge(src, dst, etype, props)
    return file_edges.freeze()


def _add_vertices(table: NodeTable, vertices: list[Any]) -> None:
    path = table.path
    with Malformed(path, "vertex") as reading:
        for index, vertex in enumerate(vertices):
            reading.index = index
            values = {
                name: _values(path, prop) for name, prop in vertex["properties"].items()
            }
            table.add(str(_value(path, vertex["id"])), str(vertex["label"]), values)


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a GraphSON file into a base layer.

    Vertices and edges are read in file order.

    Raises:
        FormatError: If the file breaks the GraphSON layout; names the
            file and the broken element.
        OSError: If the file cannot be read.
    """
    name = str(path)
    with open(path, encoding="utf-8") as file:
        try:
            document = json.load(file)
        except ValueError as error:
            raise FormatError(name, f"not JSON: {error}") from error
    return _read(name, document, schema)
