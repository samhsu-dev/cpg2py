"""Flatgraph files (Joern 4 ``cpg.bin``): reader and FlatgraphWriter.

Layout: the 8 bytes ``FLT GRPH``, a little-endian int64 offset of the
UTF-8 JSON manifest that ends the file, and zstd-compressed
little-endian arrays that the manifest entries point to.
"""

from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
from array import array
from pathlib import Path
from typing import Any, Mapping

from .._abc.base import GraphBase, GraphBuilder
from .._abc.storage import Storage
from .._exceptions import FormatError, SchemaError
from . import zstd
from .schema import JoernSchema, PropertySpec, PropertyType, Quantity

MAGIC = b"FLT GRPH"
INCOMING = 0
"""The ``inout`` value of an incoming edge entry."""
OUTGOING = 1
"""The ``inout`` value of an outgoing edge entry."""

_HEADER = len(MAGIC) + 8
_NO_STRING = -1
_EMPTY = "<empty>"
_UNKNOWN_EDGE_PROPERTY = "PROPERTY"

# Array type name of the manifest -> array module type code.
_CODES = {
    "bool": "b",
    "byte": "b",
    "short": "h",
    "int": "i",
    "long": "q",
    "ref": "q",
    "string": "i",
    "float": "f",
    "double": "d",
}

# PropertyType -> (array type name, array type code) the writer uses.
_WRITE_TYPES = {
    PropertyType.INT: ("int", "i"),
    PropertyType.STRING: ("string", "i"),
    PropertyType.BOOL: ("bool", "b"),
    PropertyType.REF: ("ref", "q"),
}


def _little_endian(values: array[Any]) -> bytes:
    if sys.byteorder == "big":  # pragma: no cover
        values = array(values.typecode, values)
        values.byteswap()
    return values.tobytes()


class _File:
    """The manifest and arrays of one flatgraph file."""

    def __init__(self, path: Path) -> None:
        self.path = str(path)
        self.raw = Path(path).read_bytes()
        if len(self.raw) < _HEADER or not self.raw.startswith(MAGIC):
            raise FormatError(self.path, "no FLT GRPH header")
        (self.end,) = struct.unpack_from("<q", self.raw, len(MAGIC))
        if not _HEADER <= self.end < len(self.raw):
            raise FormatError(self.path, f"manifest offset {self.end} out of range")
        try:
            manifest = json.loads(self.raw[self.end :].decode("utf-8"))
        except ValueError as error:
            raise FormatError(self.path, f"manifest is no JSON: {error}") from error
        if not isinstance(manifest, dict):
            raise FormatError(self.path, "manifest is no JSON object")
        self.manifest: dict[str, Any] = manifest

    def array(self, desc: Mapping[str, Any], what: str = "array") -> array[Any]:
        """Decode the array that the descriptor desc points to."""
        try:
            code = _CODES[desc["type"]]
            start = int(desc["startOffset"])
            length = int(desc["compressedLength"])
            size = int(desc["decompressedLength"])
        except (KeyError, TypeError, ValueError) as error:
            raise FormatError(self.path, f"{what}: bad descriptor {desc}") from error
        if start < _HEADER or start + length > self.end:
            raise FormatError(self.path, f"{what}: bytes out of range {desc}")
        try:
            data = zstd.decompress(self.raw[start : start + length], size)
        except FormatError as error:
            raise FormatError(self.path, f"{what}: {error.message}") from error
        values = array(code)
        if size % values.itemsize:
            raise FormatError(
                self.path, f"{what}: {size} bytes is no {desc['type']} array"
            )
        values.frombytes(data)
        if sys.byteorder == "big":  # pragma: no cover
            values.byteswap()
        return values

    def strings(self) -> list[str]:
        """Decode the string pool."""
        lengths = self.array(self.manifest["stringPoolLength"], "stringPoolLength")
        data = bytes(self.array(self.manifest["stringPoolBytes"], "stringPoolBytes"))
        if sum(lengths) != len(data) or min(lengths, default=0) < 0:
            raise FormatError(self.path, "string pool lengths do not match its bytes")
        pool: list[str] = []
        at = 0
        try:
            for n in lengths:
                pool.append(data[at : at + n].decode("utf-8"))
                at += n
        except UnicodeDecodeError as error:
            raise FormatError(self.path, f"string pool: {error}") from error
        return pool


class _Reader:
    """Turns one _File into a GraphBase."""

    def __init__(self, file: _File, schema: JoernSchema) -> None:
        self.file = file
        self.schema = schema
        self.pool = file.strings()
        self.kinds: dict[str, int] = {}
        self.counts: list[int] = []
        # Property dictionary of each position of each kind; None when
        # the position is deleted.
        self.props: list[list[dict[str, Any] | None]] = []

    def fail(self, message: str) -> FormatError:
        return FormatError(self.file.path, message)

    def read(self) -> GraphBase:
        manifest = self.file.manifest
        for kind, node in enumerate(manifest["nodes"]):
            label, count = str(node["nodeLabel"]), int(node["nnodes"])
            deleted = set(node["deletions"] or ())
            self.kinds[label] = kind
            self.counts.append(count)
            self.props.append(
                [None if seq in deleted else {"label": label} for seq in range(count)]
            )
        for entry in manifest["properties"]:
            self.read_property(entry)
        builder = GraphBuilder()
        for kind, positions in enumerate(self.props):
            for seq, props in enumerate(positions):
                if props is not None:
                    builder.add_node(str(kind << 32 | seq), props)
        for entry in manifest["edges"]:
            if entry["inout"] == OUTGOING:
                self.read_edges(entry, builder)
        return builder.freeze()

    def counts_of(self, entry: Mapping[str, Any], what: str) -> tuple[int, array[Any]]:
        """Return the kind of the entry's node label and its counts."""
        label = entry["nodeLabel"]
        kind = self.kinds.get(label)
        if kind is None:
            raise self.fail(f"{what}: node label '{label}' is not in the manifest")
        qty = self.file.array(entry["qty"], f"{what} counts")
        if len(qty) != self.counts[kind] + 1 or min(qty, default=0) < 0:
            raise self.fail(f"{what}: {len(qty)} counts for {self.counts[kind]} nodes")
        return kind, qty

    def decode(self, ftype: str, value: Any) -> Any:
        """Return the Python value of one array value, or None."""
        if ftype == "string":
            if value == _NO_STRING:
                return None
            if not 0 <= value < len(self.pool):
                raise self.fail(f"string index {value} outside the string pool")
            return self.pool[value]
        if ftype == "ref":
            return str(value)
        if ftype == "bool":
            return bool(value)
        return value

    def read_property(self, entry: Mapping[str, Any]) -> None:
        name = str(entry["propertyLabel"])
        what = f"property {entry['nodeLabel']}.{name}"
        kind, qty = self.counts_of(entry, what)
        ftype = entry["property"]["type"]
        values = self.file.array(entry["property"], what)
        if sum(qty) > len(values):
            raise self.fail(f"{what}: {sum(qty)} counted values, {len(values)} held")
        spec = self.schema.property(entry["nodeLabel"], name)
        as_list = (
            spec.quantity is Quantity.MULTI
            if spec is not None
            else max(qty, default=0) > 1
        )
        at = 0
        for seq, props in enumerate(self.props[kind]):
            count = qty[seq]
            held = [self.decode(ftype, v) for v in values[at : at + count]]
            held = [v for v in held if v is not None]
            at += count
            if props is None:
                continue
            if as_list:
                props[name] = held
            elif len(held) > 1:
                raise self.fail(f"{what}: node {seq} holds {len(held)} values")
            elif held:
                props[name] = held[0]

    def read_edges(self, entry: Mapping[str, Any], builder: GraphBuilder) -> None:
        etype = str(entry["edgeLabel"])
        what = f"edges {entry['nodeLabel']}.{etype}"
        kind, qty = self.counts_of(entry, what)
        neighbors = self.file.array(entry["neighbors"], f"{what} neighbors")
        if sum(qty) != len(neighbors):
            raise self.fail(f"{what}: {sum(qty)} counted, {len(neighbors)} neighbors")
        prop = entry.get("property")
        values = None
        ptype = ""
        if prop is not None:
            ptype = prop["type"]
            values = self.file.array(prop, f"{what} property")
            if len(values) < len(neighbors):
                raise self.fail(f"{what}: fewer property values than neighbors")
        pname = self.schema.edge_property(etype) or _UNKNOWN_EDGE_PROPERTY
        at = 0
        for seq, count in enumerate(qty[:-1]):
            src = str(kind << 32 | seq)
            for i in range(at, at + count):
                props = {}
                if values is not None:
                    value = self.decode(ptype, values[i])
                    if value is not None:
                        props[pname] = value
                try:
                    builder.add_edge(src, str(neighbors[i]), etype, props)
                except KeyError as error:
                    raise self.fail(f"{what}: edge to no node {error}") from error
            at += count


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a flatgraph file into a base layer.

    Raises:
        FormatError: If the file breaks the flatgraph layout; names the
            file and the broken element.
        OSError: If the file cannot be read.
    """
    file = _File(path)
    try:
        return _Reader(file, schema).read()
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise FormatError(file.path, f"malformed manifest: {error!r}") from error


class FlatgraphWriter:
    """Turns a storage that passed JoernSchema.check into a flatgraph
    file."""

    def __init__(self, storage: Storage, schema: JoernSchema) -> None:
        self.__storage = storage
        self.__schema = schema
        self.__pool: list[str] = []
        self.__pool_index: dict[str, int] = {}
        self.__body = bytearray()

    def write(self, path: Path) -> dict[str, str]:
        """Write the storage to path.

        Returns:
            The map from each node identifier that changed to its new
            identifier.

        Raises:
            SchemaError: If a node label, property or edge type is not
                in the schema, or a reference names no node.
            OSError: If the file cannot be written; path stays
                unchanged.
        """
        self.__pool, self.__pool_index = [], {}
        self.__body = bytearray(MAGIC + bytes(8))
        positions, new_ids = self.__assign_positions()
        nodes = [
            {
                "nodeLabel": label,
                "nnodes": len(positions[kind]),
                "deletions": [s for s, n in enumerate(positions[kind]) if n is None]
                or None,
            }
            for kind, label in enumerate(self.__schema.node_labels)
        ]
        properties = self.__properties(positions, new_ids)
        edges = self.__edges(positions, new_ids)
        lengths = array("i", (len(s.encode("utf-8")) for s in self.__pool))
        pool = "".join(self.__pool).encode("utf-8")
        manifest = {
            "version": 0,
            "nodes": nodes,
            "edges": edges,
            "properties": properties,
            "stringPoolLength": self.__array("int", lengths),
            "stringPoolBytes": self.__bytes("byte", pool),
        }
        body = self.__body
        struct.pack_into("<q", body, len(MAGIC), len(body))
        body += json.dumps(manifest).encode("utf-8")
        self.__replace(Path(path), bytes(body))
        return {nid: str(new) for nid, new in new_ids.items() if str(new) != nid}

    @staticmethod
    def __replace(path: Path, data: bytes) -> None:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            os.replace(temp, path)
        except BaseException:
            os.unlink(temp)
            raise

    # Positions

    def __assign_positions(
        self,
    ) -> tuple[list[list[str | None]], dict[str, int]]:
        """Return the node at each position of each kind, and the new
        64-bit identifier of each node."""
        schema, storage = self.__schema, self.__storage
        kept: list[dict[int, str]] = [{} for _ in schema.node_labels]
        moved: list[list[str]] = [[] for _ in schema.node_labels]
        for nid in storage.get_nodes():
            label = storage.get_node_prop(nid, "label")
            if not isinstance(label, str):
                raise SchemaError([f"node '{nid}': no label property"])
            kind = schema.kind(label)
            seq = _seq_of(nid, kind)
            if seq is None:
                moved[kind].append(nid)
            else:
                kept[kind][seq] = nid
        positions: list[list[str | None]] = []
        new_ids: dict[str, int] = {}
        for kind in range(len(schema.node_labels)):
            count = max(kept[kind], default=-1) + 1
            slots: list[str | None] = [None] * (count + len(moved[kind]))
            for seq, nid in kept[kind].items():
                slots[seq] = nid
            for i, nid in enumerate(moved[kind]):
                slots[count + i] = nid
            for seq, slot in enumerate(slots):
                if slot is not None:
                    new_ids[slot] = kind << 32 | seq
            positions.append(slots)
        return positions, new_ids

    # Arrays and the string pool

    def __bytes(self, ftype: str, data: bytes) -> dict[str, Any]:
        frame = zstd.compress(data)
        desc = {
            "type": ftype,
            "startOffset": len(self.__body),
            "compressedLength": len(frame),
            "decompressedLength": len(data),
        }
        self.__body += frame
        return desc

    def __array(self, ftype: str, values: array[Any]) -> dict[str, Any]:
        return self.__bytes(ftype, _little_endian(values))

    def __string(self, value: str) -> int:
        index = self.__pool_index.get(value)
        if index is None:
            index = self.__pool_index[value] = len(self.__pool)
            self.__pool.append(value)
        return index

    # Properties

    def __properties(
        self, positions: list[list[str | None]], new_ids: dict[str, int]
    ) -> list[dict[str, Any]]:
        schema, storage = self.__schema, self.__storage
        entries: list[dict[str, Any]] = []
        for kind, label in enumerate(schema.node_labels):
            slots = positions[kind]
            if not slots:
                continue
            props = [
                storage.get_node_props(n) or {} if n is not None else None
                for n in slots
            ]
            held = {k for p in props if p is not None for k in p} - {"label"}
            for name in held - set(schema.properties(label)):
                nid = next(n for n, p in zip(slots, props) if p and name in p)
                raise SchemaError(
                    [f"node '{nid}': property '{name}' is not a property of {label}"]
                )
            for name, spec in schema.properties(label).items():
                default = schema.default(name)
                if spec.quantity is not Quantity.ONE:
                    default = None
                if name not in held and default is None:
                    continue
                entry = self.__property(label, name, spec, default, props, new_ids)
                if entry is not None:
                    entries.append(entry)
        return entries

    def __property(
        self,
        label: str,
        name: str,
        spec: PropertySpec,
        default: Any,
        props: list[dict[str, Any] | None],
        new_ids: dict[str, int],
    ) -> dict[str, Any] | None:
        ftype, code = _WRITE_TYPES[spec.type]
        qty = array("i", [0]) * (len(props) + 1)
        values = array(code)
        for seq, p in enumerate(props):
            if p is None:
                continue
            value = p.get(name, default)
            if value is None:
                continue
            held = value if isinstance(value, list) else [value]
            qty[seq] = len(held)
            for v in held:
                values.append(self.__encode(spec.type, v, new_ids, label, name))
        if not any(qty):
            return None
        return {
            "nodeLabel": label,
            "propertyLabel": name,
            "qty": self.__array("int", qty),
            "property": self.__array(ftype, values),
        }

    def __encode(
        self,
        ptype: PropertyType,
        value: Any,
        new_ids: dict[str, int],
        label: str,
        name: str,
    ) -> int:
        if ptype is PropertyType.STRING:
            return self.__string(str(value))
        if ptype is PropertyType.REF:
            target = new_ids.get(value)
            if target is None:
                raise SchemaError(
                    [f"property {label}.{name}: reference '{value}' names no node"]
                )
            return target
        return int(value)

    # Edges

    def __edges(
        self, positions: list[list[str | None]], new_ids: dict[str, int]
    ) -> list[dict[str, Any]]:
        schema, storage = self.__schema, self.__storage
        # (kind, edge type, direction) -> own seq -> [(sort key,
        # neighbor, edge property value)]
        lists: dict[tuple[int, str, int], dict[int, list[tuple[Any, int, Any]]]] = {}
        order = 0
        for kind, slots in enumerate(positions):
            for nid in slots:
                if nid is None:
                    continue
                src = new_ids[nid]
                for eid in storage.out_edges(nid):
                    etype = eid[2]
                    if etype not in schema.edge_types:
                        raise SchemaError([f"edge {eid}: unknown edge type '{etype}'"])
                    pname = schema.edge_property(etype)
                    value = None
                    if pname is not None:
                        value = storage.get_edge_prop(eid, pname)
                        if value is None:
                            value = _EMPTY
                    dst = new_ids[eid[1]]
                    out = lists.setdefault((kind, etype, OUTGOING), {})
                    out.setdefault(src & 0xFFFFFFFF, []).append((order, dst, value))
                    into = lists.setdefault((dst >> 32, etype, INCOMING), {})
                    into.setdefault(dst & 0xFFFFFFFF, []).append(
                        ((src, order), src, value)
                    )
                    order += 1
        edge_index = {t: i for i, t in enumerate(schema.edge_types)}
        entries = []
        for kind, etype, inout in sorted(
            lists, key=lambda k: (k[0], edge_index[k[1]], k[2])
        ):
            by_seq = lists[(kind, etype, inout)]
            qty = array("i", [0]) * (len(positions[kind]) + 1)
            neighbors = array("q")
            values = array("i")
            for seq in range(len(positions[kind])):
                held = sorted(by_seq.get(seq, ()), key=lambda t: t[0])
                qty[seq] = len(held)
                for _, other, value in held:
                    neighbors.append(other)
                    if value is not None:
                        values.append(self.__string(str(value)))
            pname = schema.edge_property(etype)
            entries.append(
                {
                    "nodeLabel": schema.node_labels[kind],
                    "edgeLabel": etype,
                    "inout": inout,
                    "qty": self.__array("int", qty),
                    "neighbors": self.__array("ref", neighbors),
                    "property": self.__array("string", values)
                    if pname is not None
                    else None,
                }
            )
        return entries


def _seq_of(nid: str, kind: int) -> int | None:
    """Return seq when nid is the decimal str(kind << 32 | seq)."""
    if not (nid.isascii() and nid.isdigit()) or str(int(nid)) != nid:
        return None
    value = int(nid)
    if value >> 32 != kind:
        return None
    return value & 0xFFFFFFFF
