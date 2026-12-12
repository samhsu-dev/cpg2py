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
from typing import Any, Iterable, Iterator, Mapping

from .._abc.base import GraphBase, GraphBuilder
from .._abc.storage import EdgeId, Storage
from .._exceptions import FormatError
from . import _zstd
from ._export import FileEdges, edge_property_name, malformed
from .schema import JoernSchema, PropertyQuantity, PropertySpec, PropertyType

MAGIC = b"FLT GRPH"
INCOMING = 0
"""The ``inout`` value of an incoming edge entry."""
OUTGOING = 1
"""The ``inout`` value of an outgoing edge entry."""

_HEADER = len(MAGIC) + 8
_NO_STRING = -1
# A node ref holds seq in its low _SEQ_BITS bits and the kind above.
_SEQ_BITS = 32
_SEQ_MASK = (1 << _SEQ_BITS) - 1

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
        self.raw = path.read_bytes()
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
            data = _zstd.decompress(self.raw[start : start + length], size)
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
        with malformed(self.path, "manifest string pool"):
            lengths = self.array(self.manifest["stringPoolLength"], "stringPoolLength")
            pool_bytes = self.array(self.manifest["stringPoolBytes"], "stringPoolBytes")
        data = bytes(pool_bytes)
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
        # Properties the schema lacks, as (what, name, kind, values of
        # each position), assigned once every entry is read.
        self.unknown: list[tuple[str, str, int, list[list[Any]]]] = []
        # Node identifier string of each node ref; the edge entries
        # reuse these strings, whose hashes are then computed once.
        self.ids: dict[int, str] = {}

    def fail(self, message: str) -> FormatError:
        return FormatError(self.file.path, message)

    def entries(self, key: str) -> list[tuple[Any, str]]:
        """Return each entry of the manifest list key with the name
        that an error names it by."""
        with malformed(self.file.path, f"manifest {key}"):
            found = list(self.file.manifest[key])
        return [(entry, f"manifest {key} entry {i}") for i, entry in enumerate(found)]

    def read(self) -> GraphBase:
        path = self.file.path
        for kind, (node, element) in enumerate(self.entries("nodes")):
            with malformed(path, element):
                label, count = str(node["nodeLabel"]), int(node["nnodes"])
                deleted = set(node["deletions"] or ())
                self.kinds[label] = kind
                self.counts.append(count)
                self.props.append(
                    [
                        None if seq in deleted else {"label": label}
                        for seq in range(count)
                    ]
                )
        for entry, element in self.entries("properties"):
            with malformed(path, element):
                self.read_property(entry)
        self.assign_unknown()
        builder = GraphBuilder()
        ids = self.ids
        for kind, positions in enumerate(self.props):
            for seq, props in enumerate(positions):
                if props is not None:
                    ref = _node_ref(kind, seq)
                    nid = ids[ref] = str(ref)
                    builder.add_node(nid, props)
        edges = self.entries("edges")
        for entry, element in edges:
            with malformed(path, element):
                if entry["inout"] == OUTGOING:
                    self.read_edges(entry, builder)
        for entry, element in edges:
            with malformed(path, element):
                if entry["inout"] == INCOMING:
                    self.read_in_order(entry, builder)
        return FileEdges(builder, path).freeze()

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
        by_seq = self.values_by_seq(ftype, qty, values)
        if spec is None:
            self.unknown.append((what, name, kind, list(by_seq)))
            return
        self.assign(what, name, kind, by_seq, spec.quantity is PropertyQuantity.MULTI)

    def values_by_seq(
        self, ftype: str, qty: array[Any], values: array[Any]
    ) -> Iterator[list[Any]]:
        """Yield the decoded values of each position."""
        at = 0
        for count in qty[:-1]:
            held = [self.decode(ftype, v) for v in values[at : at + count]]
            yield [v for v in held if v is not None]
            at += count

    def assign_unknown(self) -> None:
        """Assign the properties the schema lacks; a name becomes a
        list when a node of the file holds more than one value for
        it."""
        several = {
            name
            for _, name, kind, by_seq in self.unknown
            if any(
                len(held) > 1 and props is not None
                for held, props in zip(by_seq, self.props[kind])
            )
        }
        for what, name, kind, by_seq in self.unknown:
            self.assign(what, name, kind, by_seq, name in several)

    def assign(
        self,
        what: str,
        name: str,
        kind: int,
        by_seq: Iterable[list[Any]],
        as_list: bool,
    ) -> None:
        """Put the values of each position into its properties."""
        for seq, (held, props) in enumerate(zip(by_seq, self.props[kind])):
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
        kind, qty, neighbors = self.neighbors_of(entry, what)
        prop = entry.get("property")
        values = None
        ptype = ""
        if prop is not None:
            ptype = prop["type"]
            values = self.file.array(prop, f"{what} property")
            if len(values) < len(neighbors):
                raise self.fail(f"{what}: fewer property values than neighbors")
        pname = edge_property_name(self.schema, etype)
        targets = self.names_of(neighbors)
        ids = self.ids
        add_edge = builder.add_edge
        # add_edge copies the props it is given, so edges without a
        # property value share one empty mapping.
        empty: dict[str, Any] = {}
        at = 0
        for seq, count in enumerate(qty[:-1]):
            if not count:
                continue
            ref = _node_ref(kind, seq)
            src = ids.get(ref) or str(ref)
            for i in range(at, at + count):
                props = empty
                if values is not None:
                    value = self.decode(ptype, values[i])
                    if value is not None:
                        props = {pname: value}
                try:
                    add_edge(src, targets[i], etype, props)
                except KeyError as error:
                    raise self.fail(f"{what}: edge to no node {error}") from error
            at += count

    def neighbors_of(
        self, entry: Mapping[str, Any], what: str
    ) -> tuple[int, array[Any], array[Any]]:
        """Return the kind, counts and neighbors of an edge entry."""
        kind, qty = self.counts_of(entry, what)
        neighbors = self.file.array(entry["neighbors"], f"{what} neighbors")
        if sum(qty) != len(neighbors):
            raise self.fail(f"{what}: {sum(qty)} counted, {len(neighbors)} neighbors")
        return kind, qty, neighbors

    def read_in_order(self, entry: Mapping[str, Any], builder: GraphBuilder) -> None:
        """Record the order of the edges of an incoming entry at their
        targets."""
        etype = str(entry["edgeLabel"])
        what = f"incoming edges {entry['nodeLabel']}.{etype}"
        kind, qty, neighbors = self.neighbors_of(entry, what)
        sources = self.names_of(neighbors)
        ids = self.ids
        at = 0
        for seq, count in enumerate(qty[:-1]):
            if not count:
                continue
            ref = _node_ref(kind, seq)
            srcs = sources[at : at + count]
            try:
                builder.add_in_edges(ids.get(ref) or str(ref), etype, srcs)
            except KeyError as error:
                raise self.fail(f"{what}: edge of no node {error}") from error
            at += count

    def names_of(self, refs: array[Any]) -> list[str]:
        """Return the node identifier string of each node ref."""
        names = list(map(self.ids.get, refs))
        if None in names:
            return [name or str(ref) for name, ref in zip(names, refs)]
        return names  # type: ignore[return-value]


def read(path: Path, schema: JoernSchema) -> GraphBase:
    """Read a flatgraph file into a base layer.

    Raises:
        FormatError: If the file breaks the flatgraph layout; names the
            file and the broken element.
        OSError: If the file cannot be read.
    """
    return _Reader(_File(path), schema).read()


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

        Precondition: the storage passes JoernSchema.check of the
        writer's schema. The writer does not run the check, and for a
        storage that fails it neither the file nor the raised error is
        specified; save_flatgraph runs the check first.

        Returns:
            The map from each node identifier that changed to its new
            identifier.

        Raises:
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
        self.__replace(path, bytes(body))
        return {nid: str(new) for nid, new in new_ids.items() if str(new) != nid}

    @staticmethod
    def __replace(path: Path, data: bytes) -> None:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        # After the replacement no temporary file is left to remove.
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            os.replace(temp, path)
        finally:
            Path(temp).unlink(missing_ok=True)

    # Positions

    def __assign_positions(
        self,
    ) -> tuple[list[list[str | None]], dict[str, int]]:
        """Return the node at each position of each kind, and the new
        64-bit identifier of each node."""
        schema, storage = self.__schema, self.__storage
        kept: list[dict[int, str]] = [{} for _ in schema.node_labels]
        moved: list[list[str]] = [[] for _ in schema.node_labels]
        for nid in storage.nodes():
            kind = schema.kind(str(storage.node_property(nid, "label")))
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
                    new_ids[slot] = _node_ref(kind, seq)
            positions.append(slots)
        return positions, new_ids

    # Arrays and the string pool

    def __bytes(self, ftype: str, data: bytes) -> dict[str, Any]:
        frame = _zstd.compress(data)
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
                storage.node_properties(n) if n is not None else None for n in slots
            ]
            held = {k for p in props if p is not None for k in p}
            for name, spec in schema.properties(label).items():
                default = schema.default(name)
                if spec.quantity is not PropertyQuantity.ONE:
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
                values.append(self.__encode(spec.type, v, new_ids))
        if not any(qty):
            return None
        return {
            "nodeLabel": label,
            "propertyLabel": name,
            "qty": self.__array("int", qty),
            "property": self.__array(ftype, values),
        }

    def __encode(self, ptype: PropertyType, value: Any, new_ids: dict[str, int]) -> int:
        if ptype is PropertyType.STRING:
            return self.__string(value)
        if ptype is PropertyType.REF:
            return new_ids[value]
        return int(value)

    # Edges

    def __edges(
        self, positions: list[list[str | None]], new_ids: dict[str, int]
    ) -> list[dict[str, Any]]:
        schema, storage = self.__schema, self.__storage
        # (kind, edge type, direction) -> own seq -> [(neighbor, edge
        # property value)] in storage order.
        lists: dict[tuple[int, str, int], dict[int, list[tuple[int, Any]]]] = {}

        def value_of(eid: EdgeId) -> Any:
            pname = schema.edge_property(eid[2])
            if pname is None:
                return None
            value = storage.edge_property(eid, pname)
            return schema.default(pname) if value is None else value

        for kind, slots in enumerate(positions):
            for seq, nid in enumerate(slots):
                if nid is None:
                    continue
                for eid in _parallel_edges_by_key(storage.out_edges(nid)):
                    out = lists.setdefault((kind, eid[2], OUTGOING), {})
                    out.setdefault(seq, []).append((new_ids[eid[1]], value_of(eid)))
                for eid in _parallel_edges_by_key(storage.in_edges(nid)):
                    into = lists.setdefault((kind, eid[2], INCOMING), {})
                    into.setdefault(seq, []).append((new_ids[eid[0]], value_of(eid)))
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
                held = by_seq.get(seq, ())
                qty[seq] = len(held)
                for other, value in held:
                    neighbors.append(other)
                    values.append(_NO_STRING if value is None else self.__string(value))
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


def _parallel_edges_by_key(edges: Iterable[EdgeId]) -> list[EdgeId]:
    """Return edges in their order, except that the parallel edges of
    each (source, target, edge type) take their places in edge key
    order, since the reader numbers them in neighbor order."""
    given = list(edges)
    places: dict[tuple[str, str, str], list[int]] = {}
    for i, eid in enumerate(given):
        places.setdefault(eid[:3], []).append(i)
    ordered = list(given)
    for group in places.values():
        if len(group) > 1:
            by_key = sorted((given[i] for i in group), key=lambda e: e[3])
            for i, eid in zip(group, by_key):
                ordered[i] = eid
    return ordered


def _node_ref(kind: int, seq: int) -> int:
    """Return the node ref of the node at position seq of its kind."""
    return kind << _SEQ_BITS | seq


def _seq_of(nid: str, kind: int) -> int | None:
    """Return seq when nid is the decimal str(_node_ref(kind, seq))."""
    if not (nid.isascii() and nid.isdigit()) or str(int(nid)) != nid:
        return None
    value = int(nid)
    if value >> _SEQ_BITS != kind:
        return None
    return value & _SEQ_MASK
