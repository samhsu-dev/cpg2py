"""Reader of OverflowDB files, the ``cpg.bin`` of Joern 2 and earlier.

The file is an H2 MVStore file (``_mvstore``). Its map
``stringToIntMappings`` gives the index of every node label, edge label
and property key; its map ``nodes`` holds, under each OverflowDB node
identifier, the MessagePack record of the node:

- the node identifier, the label index and a map from property key
  index to a typed value;
- the outgoing edges, then the incoming edges: each a group count,
  then per group the edge label index, the edge count and per edge the
  adjacent node identifier and a map of typed edge property values.

A typed value is the pair ``[value type id, value]``; a list value
holds typed values.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .._abc.base import GraphBase
from .._exceptions import FormatError
from . import _msgpack, _mvstore
from ._export import NodeTable, add_edge, edge_property_name
from .schema import JoernSchema

# OverflowDB ValueTypes ids (overflowdb-core 1.193).
_BOOLEAN = 0
_STRING = 1
_INTEGRAL = (2, 3, 4, 5)  # byte, short, int, long
_FLOATING = (6, 7)  # float, double
_LIST = 8
_NODE_REF = 9
_CHARACTER = 11
_ARRAYS = range(12, 21)  # arrays of byte ... boolean, and of objects
_ARRAY_CHAR = 18


class _Names:
    """The strings of stringToIntMappings by index."""

    def __init__(self, store: _mvstore.MVStore) -> None:
        self.by_index: dict[int, str] = {}
        for name, index in store.read_map(
            "stringToIntMappings", _mvstore.object_value, _mvstore.object_value
        ):
            self.by_index[index] = name

    def __call__(self, index: Any, nid: Any) -> str:
        if isinstance(index, int) and index in self.by_index:
            return self.by_index[index]
        raise FormatError("", f"node {nid}: no string with index {index!r}")


def _value(typed: Any, nid: Any) -> Any:
    """Decode one typed value ``[value type id, value]``."""
    if not isinstance(typed, list) or len(typed) != 2:
        raise FormatError("", f"node {nid}: value {typed!r} is not a typed pair")
    kind, value = typed
    if kind in (_LIST, _ARRAYS[-1]):
        return [_value(item, nid) for item in value]
    if kind == _ARRAY_CHAR:
        return [chr(item) for item in value]
    if kind in _ARRAYS:
        return list(value)
    if kind == _NODE_REF:
        return str(value)
    if kind == _CHARACTER:
        return chr(value)
    if kind in (_BOOLEAN, _STRING, *_INTEGRAL, *_FLOATING):
        return value
    raise FormatError("", f"node {nid}: value type {kind!r}")


def _held(typed: Any, nid: Any) -> list[Any]:
    """The values a node property holds: the items of a list value, or
    the one value."""
    value = _value(typed, nid)
    return value if isinstance(value, list) else [value]


def _typed_map(found: Any, nid: Any) -> dict[Any, Any]:
    if not isinstance(found, dict):
        raise FormatError("", f"node {nid}: {found!r} is not a property map")
    return found


def _int(found: Any, nid: Any, what: str) -> int:
    if not isinstance(found, int) or isinstance(found, bool):
        raise FormatError("", f"node {nid}: {what} {found!r} is not an integer")
    return found


def _record(key: Any, data: Any, names: _Names, schema: JoernSchema) -> Any:
    """Decode one node record into (node identifier, label, property
    values, outgoing edges as (target, edge type, edge properties))."""
    if not isinstance(data, bytes):
        raise FormatError("", f"node {key}: the record is not a byte array")
    unpacker = _msgpack.Unpacker(data)
    nid = _int(unpacker.value(), key, "identifier")
    if nid != key:
        raise FormatError("", f"node {key}: the record names node {nid}")
    label = names(unpacker.value(), nid)
    values: dict[str, list[Any]] = {}
    for index, typed in _typed_map(unpacker.value(), nid).items():
        values[names(index, nid)] = _held(typed, nid)
    edges: list[tuple[str, str, dict[str, Any]]] = []
    for _ in range(_int(unpacker.value(), nid, "edge group count")):
        etype = names(unpacker.value(), nid)
        for _ in range(_int(unpacker.value(), nid, "edge count")):
            target = str(_int(unpacker.value(), nid, "adjacent node"))
            found = list(_typed_map(unpacker.value(), nid).values())
            if len(found) > 1:
                raise FormatError("", f"node {nid}: {etype} edge with {found!r}")
            props = {}
            if found:
                props[edge_property_name(schema, etype)] = _value(found[0], nid)
            edges.append((target, etype, props))
    # The incoming edges repeat outgoing edges of other nodes and are
    # not read.
    return str(nid), label, values, edges


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read an OverflowDB file into a base layer.

    Nodes are read in identifier order; edges from the outgoing side of
    each source node, in file order.

    Raises:
        FormatError: If the file breaks the MVStore or OverflowDB
            layout; names the file and the broken element.
        OSError: If the file cannot be read.
    """
    name = str(path)
    with open(path, "rb") as file:
        data = file.read()
    try:
        store = _mvstore.MVStore(data)
        if store.map_id("nodes") is None:
            raise FormatError("", "no map nodes")
        names = _Names(store)
        table = NodeTable(name, schema)
        edges: list[tuple[str, str, str, dict[str, Any]]] = []
        for key, record in store.read_map(
            "nodes", _mvstore.object_value, _mvstore.object_value
        ):
            nid, label, values, out = _record(key, record, names, schema)
            table.add(nid, label, values)
            edges.extend((nid, *edge) for edge in out)
    except FormatError as error:
        if error.path:
            raise
        raise FormatError(name, error.message) from None
    builder = table.builder()
    for src, dst, etype, props in edges:
        add_edge(builder, name, src, dst, etype, props)
    return builder.freeze()
