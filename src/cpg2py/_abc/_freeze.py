"""Creation of a GraphBase from what a GraphBuilder recorded."""

from __future__ import annotations

from array import array
from collections.abc import Iterable, Mapping, MutableSequence
from dataclasses import dataclass
from typing import Any

from ._graph_base import GraphBase
from ._incoming_order import incoming_order

_MAX_ARRAY_KEY = 0xFFFFFFFF  # largest item of an array("I")


@dataclass(frozen=True, eq=False)
class Recorded:
    """The nodes and edges a GraphBuilder recorded.

    Attributes:
        ids: Node identifiers in node index order.
        index: Node index of each node identifier.
        node_cols: Node property values by property key and node index.
        src: Source node index of each edge, in addition order.
        dst: Target node index of each edge, in addition order.
        typ: Index into types of each edge, in addition order.
        keys: Edge key of each edge that was given one, by the position
            of the edge in addition order.
        types: Edge types.
        edge_cols: Edge property values by property key and position
            in addition order.
        named_in: Supplied incoming orders, per named edge type: the
            source node indices, target node indices and positions of
            its named edges, where the position counts named edges in
            call and source order.
        named_count: Number of named edges.
    """

    ids: list[str]
    index: dict[str, int]
    node_cols: dict[str, dict[int, Any]]
    src: array[int]
    dst: array[int]
    typ: array[int]
    keys: dict[int, int]
    types: list[str]
    edge_cols: dict[str, dict[int, Any]]
    named_in: dict[str, tuple[array[int], array[int], array[int]]]
    named_count: int


@dataclass(frozen=True, eq=False)
class Outgoing:
    """The edges in edge index order: sorted by source, the edges of
    one source in addition order.

    Attributes:
        off: Start of the outgoing slice of each node; length is node
            count + 1.
        dst: Target node index of each edge index.
        typ: Edge type index of each edge index.
        key: Edge key of each edge index.
        old_of: Position in addition order of each edge index.
    """

    off: array[int]
    dst: array[int]
    typ: array[int]
    key: MutableSequence[int]
    old_of: array[int]


def freeze(recorded: Recorded) -> GraphBase:
    """Create the GraphBase of recorded.

    Raises:
        ValueError: If two edges with the same source, target and edge
            type have the same recorded edge key, or the supplied
            incoming orders name more edges from a source of an edge
            type than the target has.
    """
    out, new_of = _outgoing(recorded)
    in_off, in_edge = _incoming(recorded, out)
    edge_cols = _edge_columns(recorded.edge_cols, new_of)
    return GraphBase(
        ids=recorded.ids,
        index=recorded.index,
        node_keys=_key_tuples(len(recorded.ids), recorded.node_cols),
        node_cols=recorded.node_cols,
        out_off=out.off,
        out_dst=out.dst,
        out_typ=out.typ,
        out_key=out.key,
        types=recorded.types,
        in_off=in_off,
        in_edge=in_edge,
        edge_keys=_key_tuples(len(new_of), edge_cols),
        edge_cols=edge_cols,
    )


def _edge_columns(
    recorded: dict[str, dict[int, Any]], new_of: array[int]
) -> dict[str, dict[int, Any]]:
    """Return the recorded edge property columns by edge index."""
    return {
        name: {new_of[old]: value for old, value in col.items()}
        for name, col in recorded.items()
    }


def _outgoing(recorded: Recorded) -> tuple[Outgoing, array[int]]:
    """Return the edges in edge index order, and the edge index of
    each position in addition order."""
    added_dst, added_typ = recorded.dst, recorded.typ
    out_off = _offsets(len(recorded.ids), recorded.src)
    new_of, old_of = _source_order(out_off, recorded.src)
    out = Outgoing(
        off=out_off,
        dst=array("q", map(added_dst.__getitem__, old_of)),
        typ=array(added_typ.typecode, map(added_typ.__getitem__, old_of)),
        key=_empty_keys(recorded.keys, len(old_of)),
        old_of=old_of,
    )
    if recorded.keys:
        _assign_keys(recorded, out)
    return out, new_of


def _incoming(recorded: Recorded, out: Outgoing) -> tuple[array[int], array[int]]:
    """Return the start of the incoming slice of each node and the
    edge indices of the incoming slices."""
    out_dst = out.dst
    order: Iterable[int] = range(len(out_dst))
    if recorded.named_in or not recorded.keys:
        order = incoming_order(recorded, out)
    in_off = _offsets(len(recorded.ids), recorded.dst)
    # Stable counting sort by target, over the edges the supplied
    # incoming orders name followed by the others in edge index order.
    in_edge = array("q", [0]) * len(out_dst)
    fill = list(in_off[: len(in_off) - 1])
    for new in order:
        d = out_dst[new]
        in_edge[fill[d]] = new
        fill[d] += 1
    return in_off, in_edge


def _offsets(nodes: int, ends: array[int]) -> array[int]:
    """Return the start of the slice of each node among the edges
    sorted by the node index that ends gives each edge."""
    counts = [0] * nodes
    for n in ends:
        counts[n] += 1
    offsets = array("q", [0]) * (nodes + 1)
    total = 0
    for i, c in enumerate(counts):
        offsets[i] = total
        total += c
    offsets[nodes] = total
    return offsets


def _source_order(
    out_off: array[int], src: array[int]
) -> tuple[array[int], array[int]]:
    """Stable counting sort by source: return the edge index of each
    position in addition order, and its inverse."""
    new_of = array("q", [0]) * len(src)
    fill = list(out_off[: len(out_off) - 1])
    for old, s in enumerate(src):
        new_of[old] = fill[s]
        fill[s] += 1
    old_of = array("q", [0]) * len(src)
    for old, new in enumerate(new_of):
        old_of[new] = old
    return new_of, old_of


def _key_tuples(
    count: int, cols: Mapping[str, Mapping[int, Any]]
) -> list[tuple[str, ...]]:
    """Return the property key tuple of each index, shared if equal."""
    # Bit b of the mask of an index marks the b-th key of cols.
    mask = [0] * count
    for bit, col in enumerate(cols.values()):
        flag = 1 << bit
        for idx in col:
            mask[idx] |= flag
    names = list(cols)
    shared = {
        m: tuple(name for b, name in enumerate(names) if m >> b & 1) for m in set(mask)
    }
    return list(map(shared.__getitem__, mask))


def _empty_keys(recorded: Mapping[int, int], edges: int) -> MutableSequence[int]:
    """Return the edge key 0 for each edge index, in an array unless a
    recorded edge key is too large for its items."""
    if recorded and max(recorded.values()) > _MAX_ARRAY_KEY:
        return [0] * edges
    return array("I", [0]) * edges


def _assign_keys(recorded: Recorded, out: Outgoing) -> None:
    """Give the edges of each outgoing slice their edge keys: the
    recorded ones first, then the smallest free ones."""
    keys, off, old_of = recorded.keys, out.off, out.old_of
    out_dst, out_typ, out_key = out.dst, out.typ, out.key
    for node in range(len(off) - 1):
        held: dict[tuple[int, int], set[int]] = {}
        # Edges with no recorded key, by target and edge type.
        free: dict[tuple[int, int], list[int]] = {}
        for e in range(off[node], off[node + 1]):
            key = keys.get(old_of[e])
            group = (out_dst[e], out_typ[e])
            if key is None:
                free.setdefault(group, []).append(e)
                continue
            used = held.setdefault(group, set())
            if key in used:
                raise _duplicate_key(recorded, old_of[e])
            used.add(key)
            out_key[e] = key
        _reserve_smallest_keys(free, held, out_key)


def _reserve_smallest_keys(
    free: dict[tuple[int, int], list[int]],
    held: dict[tuple[int, int], set[int]],
    out_key: MutableSequence[int],
) -> None:
    """Give each edge of free, listed under its target and edge type,
    the smallest edge key that the edges of that target and edge type
    do not hold yet."""
    for group, edges in free.items():
        used = held.get(group, ())
        key = 0
        for e in edges:
            while key in used:
                key += 1
            out_key[e] = key
            key += 1


def _duplicate_key(recorded: Recorded, old: int) -> ValueError:
    """Return the error of an edge whose recorded key is held."""
    ids = recorded.ids
    source, target = ids[recorded.src[old]], ids[recorded.dst[old]]
    key = recorded.keys[old]
    # A key of very many digits has no decimal text; it is left out.
    shown = f" {key}" if key <= _MAX_ARRAY_KEY else ""
    return ValueError(
        f"duplicate edge key{shown} from '{source}' to '{target}'"
        f" of type '{recorded.types[recorded.typ[old]]}'"
    )
