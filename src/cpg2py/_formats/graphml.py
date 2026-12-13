"""Reader of a GraphML file (joern-export --format graphml)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .._abc.base import GraphBase
from .._exceptions import FormatError
from ._export import DECODERS, FileEdges, NodeTable, single_edge_property
from .schema import JoernSchema

# The root element of a GraphML file and the data keys under which
# joern-export writes the node label and the edge type.
_ROOT = "graphml"
_NODE_LABEL = "labelV"
_EDGE_LABEL = "labelE"


def _local(tag: str) -> str:
    """The tag without its namespace."""
    return tag.rpartition("}")[2]


class _ElementReader:
    """Turns the elements of one GraphML file into a base layer."""

    def __init__(self, path: Path, schema: JoernSchema) -> None:
        self.path = str(path)
        self.schema = schema
        # Key id -> (attr.name, decoder).
        self.keys: dict[str, tuple[str, Callable[[str], Any]]] = {}
        self.table = NodeTable(self.path, schema)
        self.edges: list[tuple[str, str, str, dict[str, Any]]] = []

    def fail(self, message: str) -> FormatError:
        """Return the FormatError that names the file and message."""
        return FormatError(self.path, message)

    def key(self, elem: ET.Element) -> None:
        """Record the name and decoder that a key element declares."""
        kid, name = elem.get("id"), elem.get("attr.name")
        ktype = elem.get("attr.type", "string")
        decode = DECODERS.get(ktype)
        if kid is None or name is None or decode is None:
            raise self.fail(f"key {kid!r}: attr.name {name!r}, attr.type {ktype!r}")
        self.keys[kid] = (name, decode)

    def data(self, owner: ET.Element) -> list[tuple[str, Any]]:
        """The (key id, value) pairs of the data children of owner."""
        pairs = []
        for child in owner:
            if _local(child.tag) != "data":
                continue
            kid = child.get("key", "")
            if kid not in self.keys:
                raise self.fail(f"data element with undeclared key {kid!r}")
            _, decode = self.keys[kid]
            try:
                pairs.append((kid, decode(child.text or "")))
            except ValueError as error:
                raise self.fail(f"key {kid}: {error}") from error
        return pairs

    def node(self, elem: ET.Element) -> None:
        """Record the node of a node element in the node table."""
        nid = elem.get("id")
        label = None
        values: dict[str, list[Any]] = {}
        for kid, value in self.data(elem):
            if kid == _NODE_LABEL:
                label = value
            else:
                values.setdefault(self.keys[kid][0], []).append(value)
        if nid is None or label is None:
            raise self.fail(f"node {nid!r} without id or {_NODE_LABEL}")
        self.table.add(nid, label, values)

    def edge(self, elem: ET.Element) -> None:
        """Record the edge of an edge element."""
        src, dst = elem.get("source"), elem.get("target")
        etype = None
        values = []
        for kid, value in self.data(elem):
            if kid == _EDGE_LABEL:
                etype = value
            else:
                values.append(value)
        if src is None or dst is None or etype is None:
            raise self.fail(f"edge {src!r} -> {dst!r} without ends or {_EDGE_LABEL}")
        try:
            props = single_edge_property(self.schema, etype, values)
        except ValueError as error:
            raise self.fail(f"edge {src} -> {dst}: {error}") from error
        self.edges.append((src, dst, etype, props))

    def element(self, elem: ET.Element) -> str:
        """Read one closed element and return its tag.

        Clear a node or edge element once read.
        """
        tag = _local(elem.tag)
        if tag == "key":
            self.key(elem)
        elif tag == "node":
            self.node(elem)
            elem.clear()
        elif tag == "edge":
            self.edge(elem)
            elem.clear()
        return tag

    def read(self) -> GraphBase:
        """Return the base layer of the nodes and edges of the file."""
        tag = ""
        try:
            for _, elem in ET.iterparse(self.path, events=("end",)):
                tag = self.element(elem)
        except ET.ParseError as error:
            raise self.fail(f"malformed XML: {error}") from error
        # The root element is the last one that closes.
        if tag != _ROOT:
            raise self.fail(f"root element {tag!r}, not {_ROOT}")
        file_edges = FileEdges(self.table.builder(), self.path)
        for src, dst, etype, props in self.edges:
            file_edges.add_edge(src, dst, etype, props)
        return file_edges.freeze()


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a GraphML file into a base layer.

    Nodes and edges are read in file order; an edge may precede its
    nodes. Joern leaves properties of property quantity MULTI out of
    this format.

    Raises:
        FormatError: If the file breaks the GraphML layout; names the
            file and the broken element.
        OSError: If the file cannot be read.
    """
    return _ElementReader(path, schema).read()
