"""Reader for OverflowDB files.

Joern versions before 4 use this format for ``cpg.bin``.

The file is an H2 MVStore file (``_mvstore``). Its map
``stringToIntMappings`` gives the index of every node label, edge type
and property key; its map ``nodes`` holds, under each OverflowDB node
identifier, the MessagePack record of the node:

- the node identifier, the node label index and a map from property
  key index to the property value;
- the outgoing edges, then the incoming edges: each a group count,
  then per group the edge type index, the edge count and per edge the
  adjacent node identifier and a map from property key index to the
  edge property value.

Every property value is stored as the pair ``[value type id, value]``;
the items of a list or object array are such pairs, the items of a
primitive array plain values of its item type.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..._abc.base import GraphBase
from ..._exceptions import FormatError
from .._export import FileEdges, NodeTable, edge_property_name
from ..schema import JoernSchema
from . import _msgpack, _mvstore
from ._exceptions import DecodeError
from ._mvstore_values import object_value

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
_SINGLE = (_BOOLEAN, _STRING, *_INTEGRAL, *_FLOATING, _NODE_REF, _CHARACTER)


class _Names:
    """The strings of stringToIntMappings by index."""

    def __init__(self, by_index: dict[int, str]) -> None:
        self.by_index = by_index

    def __call__(self, index: Any, nid: Any) -> str:
        if isinstance(index, int) and index in self.by_index:
            return self.by_index[index]
        raise DecodeError(f"node {nid}: no string with index {index!r}")


def _read_names(store: _mvstore.MVStore) -> _Names:
    """Read the map stringToIntMappings of an MVStore file."""
    entries = store.read_map("stringToIntMappings", object_value, object_value)
    return _Names({index: name for name, index in entries})


def _is_int(value: Any) -> bool:
    # The decoder gives an integer as an int and a boolean as a bool.
    return type(value) is int


def _fits(vtype: int, value: Any) -> bool:
    """Check whether value matches the single-value type id vtype.

    Use the representation packed by NodeSerializer.
    """
    if vtype == _BOOLEAN:
        return isinstance(value, bool)
    if vtype == _STRING:
        return isinstance(value, str)
    if vtype in _INTEGRAL or vtype == _NODE_REF:
        return _is_int(value)
    if vtype in _FLOATING:
        return isinstance(value, float)
    return _is_int(value) and 0 <= value <= _CHAR_MAX  # _CHARACTER


def _single(vtype: int, value: Any, nid: Any) -> Any:
    """Decode the value of the single-value type id vtype."""
    if not _fits(vtype, value):
        raise DecodeError(f"node {nid}: {value!r} does not fit value type {vtype}")
    if vtype == _NODE_REF:
        return str(value)
    if vtype == _CHARACTER:
        return chr(value)
    return value


def _value(pair: Any, nid: Any) -> Any:
    """Decode one property value.

    The stored pair is ``[value type id, value]``.
    """
    if not isinstance(pair, list) or len(pair) != 2:
        raise DecodeError(f"node {nid}: {pair!r} is not a [value type id, value] pair")
    vtype, value = pair
    if not _is_int(vtype) or not (
        vtype in _SINGLE or vtype in _ARRAY_ITEMS or vtype in (_LIST, _ARRAY_OBJECT)
    ):
        raise DecodeError(f"node {nid}: value type {vtype!r}")
    if vtype in _SINGLE:
        return _single(vtype, value, nid)
    if not isinstance(value, list):
        raise DecodeError(f"node {nid}: {value!r} does not fit value type {vtype}")
    if vtype in _ARRAY_ITEMS:
        return [_single(_ARRAY_ITEMS[vtype], item, nid) for item in value]
    return [_value(item, nid) for item in value]


def _held(typed: Any, nid: Any) -> list[Any]:
    """Return the values of a node property.

    Return the items of a list value or the single value.
    """
    value = _value(typed, nid)
    return value if isinstance(value, list) else [value]


def _typed_map(found: Any, nid: Any) -> dict[Any, Any]:
    if not isinstance(found, dict):
        raise DecodeError(f"node {nid}: {found!r} is not a property map")
    return found


def _int(found: Any, nid: Any, what: str) -> int:
    # The check of _is_int, written out: a call here adds to the time
    # of every identifier and count read.
    if type(found) is not int:
        raise DecodeError(f"node {nid}: {what} {found!r} is not an integer")
    return found


def _count(found: Any, nid: Any, what: str) -> int:
    count = _int(found, nid, what)
    if count < 0:
        raise DecodeError(f"node {nid}: {what} {count} is negative")
    return count


class _RecordReader:
    """The values of one node record in file order."""

    def __init__(self, data: bytes, names: _Names, schema: JoernSchema) -> None:
        self._unpacker = _msgpack.Unpacker(data)
        self._value = self._unpacker.value
        self._names = names
        self._schema = schema
        self.nid: Any = None

    def identifier(self, key: Any) -> int:
        """Return the node identifier, which is the map key."""
        nid = _int(self._value(), key, "identifier")
        if nid != key:
            raise DecodeError(f"node {key}: the record names node {nid}")
        self.nid = nid
        return nid

    def label(self) -> str:
        """Return the node label that the next value indexes."""
        return self._names(self._value(), self.nid)

    def values(self) -> dict[str, list[Any]]:
        """Return the values each node property holds."""
        nid = self.nid
        return {
            self._names(index, nid): _held(typed, nid)
            for index, typed in _typed_map(self._value(), nid).items()
        }

    def out_edges(self) -> list[tuple[str, str, dict[str, Any]]]:
        """Return the outgoing edges.

        Each entry is a tuple of (target, edge type, edge properties).
        """
        value, nid = self._value, self.nid
        edges: list[tuple[str, str, dict[str, Any]]] = []
        for _ in range(_count(value(), nid, "edge group count")):
            etype = self._names(value(), nid)
            for _ in range(_count(value(), nid, "edge count")):
                target = str(_int(value(), nid, "adjacent node"))
                found = list(_typed_map(value(), nid).values())
                if len(found) > 1:
                    raise DecodeError(f"node {nid}: {etype} edge with {found!r}")
                props = {}
                if found:
                    pname = edge_property_name(self._schema, etype)
                    props[pname] = _value(found[0], nid)
                edges.append((target, etype, props))
        return edges

    def in_edges(self) -> list[tuple[str, list[str]]]:
        """Return the incoming edges as (edge type, sources) per group.

        The incoming edges repeat outgoing edges of other nodes; only
        their order is read, so their properties are checked and
        dropped.
        """
        value, nid = self._value, self.nid
        incoming: list[tuple[str, list[str]]] = []
        for _ in range(_count(value(), nid, "edge group count")):
            etype = self._names(value(), nid)
            sources = []
            for _ in range(_count(value(), nid, "edge count")):
                sources.append(str(_int(value(), nid, "adjacent node")))
                _typed_map(value(), nid)
            incoming.append((etype, sources))
        return incoming

    def end(self) -> None:
        """Check that the record holds no value after those read."""
        unpacker = self._unpacker
        if unpacker.at != len(unpacker.data):
            raise DecodeError(f"node {self.nid}: value after the incoming edges")


def _record(key: Any, reader: _RecordReader) -> Any:
    """Decode the node record of reader held under key.

    Return (node identifier, node label, property values, outgoing
    edges, incoming edges). Each outgoing edge gives (target, edge type,
    edge properties). Each incoming group gives (edge type, sources).
    """
    nid = reader.identifier(key)
    label = reader.label()
    values = reader.values()
    out, into = reader.out_edges(), reader.in_edges()
    reader.end()
    return str(nid), label, values, out, into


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
    table = NodeTable(name, schema)
    try:
        edges, incoming = _read_nodes(data, table, schema)
    except DecodeError as error:
        raise FormatError(name, str(error)) from error
    file_edges = FileEdges(table.builder(), name)
    for src, dst, etype, props in edges:
        file_edges.add_edge(src, dst, etype, props)
    file_edges.add_in_edges(incoming)
    return file_edges.freeze()


_Edges = list[tuple[str, str, str, dict[str, Any]]]
_Incoming = list[tuple[str, str, list[str]]]


def _read_nodes(
    data: bytes, table: NodeTable, schema: JoernSchema
) -> tuple[_Edges, _Incoming]:
    # Adds each record's node to table; returns the rest of the graph.
    store = _mvstore.MVStore.parse(data)
    records = store.read_map("nodes", object_value, object_value)
    names = _read_names(store)
    edges: _Edges = []
    incoming: _Incoming = []
    for key, record in records:
        if not isinstance(record, bytes):
            raise DecodeError(f"node {key}: the record is not a byte array")
        reader = _RecordReader(record, names, schema)
        nid, label, values, out, into = _record(key, reader)
        _add_defaults(table, label, values)
        table.add(nid, label, values)
        edges.extend((nid, *edge) for edge in out)
        incoming.extend((nid, etype, srcs) for etype, srcs in into)
    return edges, incoming


def _add_defaults(table: NodeTable, label: str, values: dict[str, list[Any]]) -> None:
    """Apply schema defaults for the node label.

    Set each property missing from values. This runs once per node.
    """
    for pname in table.schema.properties(label):
        if pname in values:
            continue
        default = table.default(label, pname)
        if default is not None:
            values[pname] = [default]
