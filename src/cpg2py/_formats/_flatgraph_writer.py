"""Writer of flatgraph files (Joern 4 ``cpg.bin``): FlatgraphWriter."""

from __future__ import annotations

import os
import tempfile
from array import array
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .._abc.storage import EdgeId, Storage
from .._decimal import file_int
from ._flatgraph_body import FlatgraphBody
from ._flatgraph_file import INCOMING, NO_STRING, OUTGOING, node_ref, seq_of
from .schema import JoernSchema, PropertyQuantity, PropertySpec, PropertyType

# PropertyType -> (array type name, array type code) the writer uses.
_WRITE_TYPES = {
    PropertyType.INT: ("int", "i"),
    PropertyType.STRING: ("string", "i"),
    PropertyType.BOOL: ("bool", "b"),
    PropertyType.REF: ("ref", "q"),
}

# The node at each position of each kind; None at a position no node
# takes.
_Positions = list[list[str | None]]

# (kind, edge type, direction) of one edge array of the file.
_EdgeGroup = tuple[int, str, int]

# Own position -> [(neighbor, edge property value)] in storage order.
_EdgeLists = dict[int, list[tuple[int, Any]]]


@dataclass(frozen=True)
class _Column:
    """One property of the nodes of one kind.

    Attributes:
        label: Node label of the kind.
        name: Property key.
        spec: Type and quantity of the property.
        default: Value of a node that lacks the property; None writes
            no value for it.
    """

    label: str
    name: str
    spec: PropertySpec
    default: Any


class FlatgraphWriter:
    """A writer for flatgraph files.

    It converts a storage that passed JoernSchema.check.
    """

    def __init__(self, storage: Storage, schema: JoernSchema) -> None:
        self._storage = storage
        self._schema = schema
        self._body = FlatgraphBody()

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
            ValueError: For invalid integer text in a schema default.
            OSError: If the file cannot be written; path stays
                unchanged.
        """
        self._body = FlatgraphBody()
        positions, new_ids = self._assign_positions()
        # The arrays lie in the file in the order of these calls.
        properties = self._properties(positions, new_ids)
        edges = self._edges(positions, new_ids)
        manifest = {
            "version": 0,
            "nodes": self._nodes(positions),
            "edges": edges,
            "properties": properties,
            **self._body.string_pool(),
        }
        self._replace(path, self._body.finish(manifest))
        return {nid: str(new) for nid, new in new_ids.items() if str(new) != nid}

    @staticmethod
    def _replace(path: Path, data: bytes) -> None:
        fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        # After the replacement no temporary file is left to remove.
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            os.replace(temp, path)
        finally:
            Path(temp).unlink(missing_ok=True)

    def _nodes(self, positions: _Positions) -> list[dict[str, Any]]:
        return [
            {
                "nodeLabel": label,
                "nnodes": len(positions[kind]),
                "deletions": [s for s, n in enumerate(positions[kind]) if n is None]
                or None,
            }
            for kind, label in enumerate(self._schema.node_labels)
        ]

    # Positions

    def _assign_positions(self) -> tuple[_Positions, dict[str, int]]:
        """Return the node at each position of each node kind.

        Also return the new 64-bit node identifier of each node.
        """
        kept, moved = self._kept_and_moved()
        positions: _Positions = []
        new_ids: dict[str, int] = {}
        for kind, held in enumerate(kept):
            count = max(held, default=-1) + 1
            slots: list[str | None] = [None] * count
            for seq, nid in held.items():
                slots[seq] = nid
            slots += moved[kind]
            for seq, slot in enumerate(slots):
                if slot is not None:
                    new_ids[slot] = node_ref(kind, seq)
            positions.append(slots)
        return positions, new_ids

    def _kept_and_moved(self) -> tuple[list[dict[int, str]], list[list[str]]]:
        """Separate nodes by whether they keep their position.

        For each node kind, return the nodes that keep the position
        their node identifier names, indexed by that position, and the
        other nodes in storage order.
        """
        schema, storage = self._schema, self._storage
        kept: list[dict[int, str]] = [{} for _ in schema.node_labels]
        moved: list[list[str]] = [[] for _ in schema.node_labels]
        for nid in storage.nodes():
            kind = schema.kind(str(storage.node_property(nid, "label")))
            seq = seq_of(nid, kind)
            if seq is None:
                moved[kind].append(nid)
            else:
                kept[kind][seq] = nid
        return kept, moved

    # Properties

    def _properties(
        self, positions: _Positions, new_ids: dict[str, int]
    ) -> list[dict[str, Any]]:
        schema, storage = self._schema, self._storage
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
                one = spec.quantity is PropertyQuantity.ONE
                default = schema.default(name) if one else None
                if name not in held and default is None:
                    continue
                column = _Column(label, name, spec, default)
                entry = self._property(column, props, new_ids)
                if entry is not None:
                    entries.append(entry)
        return entries

    def _property(
        self,
        column: _Column,
        props: list[dict[str, Any] | None],
        new_ids: dict[str, int],
    ) -> dict[str, Any] | None:
        ptype = column.spec.type
        ftype, code = _WRITE_TYPES[ptype]
        qty = array("i", [0]) * (len(props) + 1)
        values = array(code)
        for seq, p in enumerate(props):
            value = None if p is None else p.get(column.name, column.default)
            if value is None:
                continue
            held = value if isinstance(value, list) else [value]
            qty[seq] = len(held)
            for v in held:
                values.append(self._encode(ptype, v, new_ids))
        if not any(qty):
            return None
        return {
            "nodeLabel": column.label,
            "propertyLabel": column.name,
            "qty": self._body.array("int", qty),
            "property": self._body.array(ftype, values),
        }

    def _encode(self, ptype: PropertyType, value: Any, new_ids: dict[str, int]) -> int:
        if ptype is PropertyType.STRING:
            return self._body.string(value)
        if ptype is PropertyType.REF:
            return new_ids[value]
        return file_int(value)

    # Edges

    def _edges(
        self, positions: _Positions, new_ids: dict[str, int]
    ) -> list[dict[str, Any]]:
        lists = self._edge_lists(positions, new_ids)
        edge_index = {t: i for i, t in enumerate(self._schema.edge_types)}
        groups = sorted(lists, key=lambda g: (g[0], edge_index[g[1]], g[2]))
        return [self._edge_entry(g, lists[g], len(positions[g[0]])) for g in groups]

    def _edge_lists(
        self, positions: _Positions, new_ids: dict[str, int]
    ) -> dict[_EdgeGroup, _EdgeLists]:
        storage, value_of = self._storage, self._edge_value
        lists: dict[_EdgeGroup, _EdgeLists] = {}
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
        return lists

    def _edge_value(self, eid: EdgeId) -> Any:
        """Return the edge property value the file holds for eid.

        Return None for an edge type without an edge property.
        """
        pname = self._schema.edge_property(eid[2])
        if pname is None:
            return None
        value = self._storage.edge_property(eid, pname)
        return self._schema.default(pname) if value is None else value

    def _edge_entry(
        self, group: _EdgeGroup, by_seq: _EdgeLists, count: int
    ) -> dict[str, Any]:
        """Write the arrays of one group of count positions.

        Return the manifest entry for the group.
        """
        kind, etype, inout = group
        qty = array("i", [0]) * (count + 1)
        neighbors = array("q")
        values = array("i")
        for seq in range(count):
            held = by_seq.get(seq, ())
            qty[seq] = len(held)
            for other, value in held:
                neighbors.append(other)
                values.append(self._string_or_none(value))
        entry: dict[str, Any] = {"nodeLabel": self._schema.node_labels[kind]}
        entry.update(edgeLabel=etype, inout=inout)
        entry["qty"] = self._body.array("int", qty)
        entry["neighbors"] = self._body.array("ref", neighbors)
        with_property = self._schema.edge_property(etype) is not None
        entry["property"] = (
            self._body.array("string", values) if with_property else None
        )
        return entry

    def _string_or_none(self, value: Any) -> int:
        return NO_STRING if value is None else self._body.string(value)


def _parallel_edges_by_key(edges: Iterable[EdgeId]) -> list[EdgeId]:
    """Return edges with parallel edges in edge key order.

    Keep the original order except within the positions of each (source,
    target, edge type) group. The reader numbers parallel edges in
    neighbor order.
    """
    given = list(edges)
    places: dict[tuple[str, str, str], list[int]] = {}
    for i, eid in enumerate(given):
        places.setdefault(eid[:3], []).append(i)
    ordered = list(given)
    for group in places.values():
        if len(group) > 1:
            by_key = sorted((given[i] for i in group), key=lambda e: e[3])
            for i, eid in zip(group, by_key, strict=True):
                ordered[i] = eid
    return ordered
