"""Reader of OverflowDB files, the ``cpg.bin`` of Joern 2 and earlier.

The file is an H2 MVStore file (``_mvstore``). Its map
``stringToIntMappings`` gives the index of every node label, edge label
and property key; its map ``nodes`` holds, under each OverflowDB node
identifier, the MessagePack record of the node:

- the node identifier, the label index and a map from property key
  index to the property value;
- the outgoing edges, then the incoming edges: each a group count,
  then per group the edge label index, the edge count and per edge the
  adjacent node identifier and a map from property key index to the
  edge property value.

Every property value is stored as the pair ``[value type id, value]``;
the items of a list or object array are such pairs, the items of a
primitive array plain values of its item type.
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
_ARRAY_OBJECT = 20
# ARRAY_BYTE ... ARRAY_BOOL (12 to 19) -> the value type id of their
# items: byte, short, int, long, float, double, char, boolean.
_ARRAY_ITEMS = {12: 2, 13: 3, 14: 4, 15: 5, 16: 6, 17: 7, 18: _CHARACTER, 19: _BOOLEAN}
_CHAR_MAX = 0xFFFF  # a Java char is one UTF-16 code unit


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


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fits(kind: int, value: Any) -> bool:
    """Whether value is a value of the single-value type kind, as
    NodeSerializer packs it."""
    if kind == _BOOLEAN:
        return isinstance(value, bool)
    if kind == _STRING:
        return isinstance(value, str)
    if kind in _INTEGRAL or kind == _NODE_REF:
        return _is_int(value)
    if kind in _FLOATING:
        return isinstance(value, float)
    return _is_int(value) and 0 <= value <= _CHAR_MAX  # _CHARACTER


def _single(kind: int, value: Any, nid: Any) -> Any:
    """Decode the value of the single-value type kind."""
    if not _fits(kind, value):
        raise FormatError("", f"node {nid}: {value!r} does not fit value type {kind}")
    if kind == _NODE_REF:
        return str(value)
    if kind == _CHARACTER:
        return chr(value)
    return value


def _value(pair: Any, nid: Any) -> Any:
    """Decode one property value, stored as the pair
    ``[value type id, value]``."""
    if not isinstance(pair, list) or len(pair) != 2:
        raise FormatError(
            "", f"node {nid}: {pair!r} is not a [value type id, value] pair"
        )
    kind, value = pair
    single = (_BOOLEAN, _STRING, *_INTEGRAL, *_FLOATING, _NODE_REF, _CHARACTER)
    if not _is_int(kind) or not (
        kind in single or kind in _ARRAY_ITEMS or kind in (_LIST, _ARRAY_OBJECT)
    ):
        raise FormatError("", f"node {nid}: value type {kind!r}")
    if kind in single:
        return _single(kind, value, nid)
    if not isinstance(value, list):
        raise FormatError("", f"node {nid}: {value!r} does not fit value type {kind}")
    if kind in _ARRAY_ITEMS:
        return [_single(_ARRAY_ITEMS[kind], item, nid) for item in value]
    return [_value(item, nid) for item in value]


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
    values, outgoing edges as (target, edge type, edge properties),
    incoming edges as (edge type, sources) per edge label group)."""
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
    # The incoming edges repeat outgoing edges of other nodes; only
    # their order is read, so their properties are checked and dropped.
    incoming: list[tuple[str, list[str]]] = []
    for _ in range(_int(unpacker.value(), nid, "edge group count")):
        etype = names(unpacker.value(), nid)
        sources = []
        for _ in range(_int(unpacker.value(), nid, "edge count")):
            sources.append(str(_int(unpacker.value(), nid, "adjacent node")))
            _typed_map(unpacker.value(), nid)
        incoming.append((etype, sources))
    return str(nid), label, values, edges, incoming


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read an OverflowDB file into a base layer.

    Nodes are read in identifier order; edges from the outgoing side of
    each source, in file order; the incoming edges of each node in the
    order of its incoming side. A property of property quantity ONE
    that a record lacks takes its schema default.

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
        incoming: list[tuple[str, str, list[str]]] = []
        for key, record in store.read_map(
            "nodes", _mvstore.object_value, _mvstore.object_value
        ):
            nid, label, values, out, into = _record(key, record, names, schema)
            # Once per node over the properties of its node label.
            for pname in schema.properties(label):
                if pname not in values:
                    default = table.default(label, pname)
                    if default is not None:
                        values[pname] = [default]
            table.add(nid, label, values)
            edges.extend((nid, *edge) for edge in out)
            incoming.extend((nid, etype, srcs) for etype, srcs in into)
    except FormatError as error:
        if error.path:
            raise
        raise FormatError(name, error.message) from None
    builder = table.builder()
    for src, dst, etype, props in edges:
        add_edge(builder, name, src, dst, etype, props)
    for dst, etype, srcs in incoming:
        try:
            builder.add_in_edges(dst, etype, srcs)
        except KeyError as error:
            raise FormatError(
                name, f"incoming {etype} edge {error.args[0]} -> {dst}: no node"
            ) from None
    try:
        return builder.freeze()
    except ValueError as error:
        raise FormatError(name, str(error)) from None
