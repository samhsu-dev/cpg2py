"""Writer of flatgraph files (Joern 4 ``cpg.bin``): FlatgraphWriter."""

from __future__ import annotations

import json
import os
import struct
import tempfile
from array import array
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .._abc.storage import EdgeId, Storage
from . import _zstd
from ._flatgraph_file import (
    INCOMING,
    MAGIC,
    NO_STRING,
    OUTGOING,
    little_endian,
    node_ref,
    seq_of,
)
from .schema import JoernSchema, PropertyQuantity, PropertySpec, PropertyType

# PropertyType -> (array type name, array type code) the writer uses.
_WRITE_TYPES = {
    PropertyType.INT: ("int", "i"),
    PropertyType.STRING: ("string", "i"),
    PropertyType.BOOL: ("bool", "b"),
    PropertyType.REF: ("ref", "q"),
}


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
            seq = seq_of(nid, kind)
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
                    new_ids[slot] = node_ref(kind, seq)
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
        return self.__bytes(ftype, little_endian(values))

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
                    values.append(NO_STRING if value is None else self.__string(value))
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
