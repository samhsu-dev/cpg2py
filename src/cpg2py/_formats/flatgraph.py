"""Reader of flatgraph files (Joern 4 ``cpg.bin``)."""

from __future__ import annotations

from array import array
from collections.abc import Callable, Iterable, Iterator, Mapping
from itertools import repeat
from pathlib import Path
from typing import Any

from .._abc.base import GraphBase, GraphBuilder
from .._exceptions import FormatError
from ._export import FileEdges, Malformed, edge_property_name
from ._flatgraph_file import (
    INCOMING,
    NO_STRING,
    OUTGOING,
    FlatgraphFile,
    node_ref,
    read_file,
)
from .schema import JoernSchema, PropertyQuantity

# The values of one property entry: (name of the entry in an error,
# property name, kind, values of each position).
_Values = tuple[str, str, int, Iterable[list[Any]]]


class _Reader:
    """Turns one FlatgraphFile into a GraphBase."""

    def __init__(self, file: FlatgraphFile, schema: JoernSchema) -> None:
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
        self.builder = GraphBuilder()

    def fail(self, message: str) -> FormatError:
        """Return the FormatError that names the file and message."""
        return FormatError(self.file.path, message)

    def each(
        self, key: str, step: Callable[[Any], None], inout: int | None = None
    ) -> None:
        """Run step on each entry of the manifest list key, or on each
        of its edge entries of the direction inout."""
        path = self.file.path
        with Malformed(path, f"manifest {key}"):
            entries = list(self.file.manifest[key])
        with Malformed(path, f"manifest {key} entry") as reading:
            for index, entry in enumerate(entries):
                reading.index = index
                if inout is None or self.direction(entry) == inout:
                    step(entry)

    def direction(self, entry: Mapping[str, Any]) -> int:
        """The direction of an edge entry; FormatError when it is
        neither INCOMING nor OUTGOING."""
        inout = entry["inout"]
        if inout not in (INCOMING, OUTGOING):
            raise self.fail(f"edge entry direction {inout!r}")
        return int(inout)

    def read(self) -> GraphBase:
        """Return the base layer of the nodes and edges of the file."""
        self.each("nodes", self.read_kind)
        self.each("properties", self.read_property)
        self.assign_unknown()
        ids = self.ids
        # The node refs of one kind are consecutive.
        for kind, positions in enumerate(self.props):
            for ref, props in enumerate(positions, node_ref(kind, 0)):
                if props is not None:
                    nid = ids[ref] = str(ref)
                    self.builder.add_node(nid, props)
        self.each("edges", self.read_edges, OUTGOING)
        self.each("edges", self.read_in_order, INCOMING)
        return FileEdges(self.builder, self.file.path).freeze()

    def read_kind(self, node: Mapping[str, Any]) -> None:
        """Record the node label, the count and the positions of the
        next node kind."""
        label, count = str(node["nodeLabel"]), int(node["nnodes"])
        deleted = set(node["deletions"] or ())
        if count < 0 or any(not 0 <= seq < count for seq in deleted):
            raise self.fail(
                f"node label {label}: node count {count}, deleted "
                f"positions {sorted(deleted)}"
            )
        self.kinds[label] = len(self.counts)
        self.counts.append(count)
        self.props.append(
            [None if seq in deleted else {"label": label} for seq in range(count)]
        )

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
            if value == NO_STRING:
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
        """Assign the values of a property entry to their nodes."""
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
        elif spec.quantity is PropertyQuantity.MULTI:
            self.assign_lists(name, kind, by_seq)
        else:
            self.assign_single((what, name, kind, by_seq))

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
        for found in self.unknown:
            _, name, kind, by_seq = found
            if name in several:
                self.assign_lists(name, kind, by_seq)
            else:
                self.assign_single(found)

    def assign_lists(self, name: str, kind: int, by_seq: Iterable[list[Any]]) -> None:
        """Put the values of each position into its properties as a
        list."""
        for held, props in zip(by_seq, self.props[kind]):
            if props is not None:
                props[name] = held

    def assign_single(self, found: _Values) -> None:
        """Put the value of each position that holds one into its
        properties; FormatError for a position that holds several."""
        what, name, kind, by_seq = found
        for seq, (held, props) in enumerate(zip(by_seq, self.props[kind])):
            if props is None:
                continue
            if len(held) > 1:
                raise self.fail(f"{what}: node {seq} holds {len(held)} values")
            if held:
                props[name] = held[0]

    def read_edges(self, entry: Mapping[str, Any]) -> None:
        """Add the edges of an outgoing edge entry to the builder."""
        etype = str(entry["edgeLabel"])
        what = f"edges {entry['nodeLabel']}.{etype}"
        kind, qty, neighbors = self.neighbors_of(entry, what)
        props = self.edge_props(entry, what, len(neighbors))
        targets = self.names_of(neighbors)
        ids = self.ids
        add_edge = self.builder.add_edge
        at = 0
        for ref, count in enumerate(qty[:-1], node_ref(kind, 0)):
            if not count:
                continue
            src = ids.get(ref) or str(ref)
            for target, edge_props in zip(targets[at : at + count], props):
                try:
                    add_edge(src, target, etype, edge_props)
                except KeyError as error:
                    raise self.fail(f"{what}: edge to no node {error}") from error
            at += count

    def edge_props(
        self, entry: Mapping[str, Any], what: str, count: int
    ) -> Iterator[dict[str, Any]]:
        """Return an iterator over the properties of each of the count
        edges of an outgoing edge entry; it decodes each value when
        that edge is reached."""
        prop = entry.get("property")
        if prop is None:
            # add_edge copies the props it is given, so edges without
            # a property value share one empty mapping.
            return repeat({})
        ptype = prop["type"]
        values = self.file.array(prop, f"{what} property")
        if len(values) < count:
            raise self.fail(f"{what}: fewer property values than neighbors")
        pname = edge_property_name(self.schema, str(entry["edgeLabel"]))
        return self.decoded_props(pname, ptype, values)

    def decoded_props(
        self, pname: str, ptype: str, values: array[Any]
    ) -> Iterator[dict[str, Any]]:
        """Yield the properties of the edge of each value."""
        empty: dict[str, Any] = {}
        decode = self.decode
        for raw in values:
            value = decode(ptype, raw)
            yield empty if value is None else {pname: value}

    def neighbors_of(
        self, entry: Mapping[str, Any], what: str
    ) -> tuple[int, array[Any], array[Any]]:
        """Return the kind, counts and neighbors of an edge entry."""
        kind, qty = self.counts_of(entry, what)
        neighbors = self.file.array(entry["neighbors"], f"{what} neighbors")
        if sum(qty) != len(neighbors):
            raise self.fail(f"{what}: {sum(qty)} counted, {len(neighbors)} neighbors")
        return kind, qty, neighbors

    def read_in_order(self, entry: Mapping[str, Any]) -> None:
        """Record the order of the edges of an incoming entry at their
        targets."""
        etype = str(entry["edgeLabel"])
        what = f"incoming edges {entry['nodeLabel']}.{etype}"
        kind, qty, neighbors = self.neighbors_of(entry, what)
        sources = self.names_of(neighbors)
        ids = self.ids
        at = 0
        for ref, count in enumerate(qty[:-1], node_ref(kind, 0)):
            if not count:
                continue
            srcs = sources[at : at + count]
            try:
                self.builder.add_in_edges(ids.get(ref) or str(ref), etype, srcs)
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
    return _Reader(read_file(path), schema).read()
