"""Immutable base layer of a storage and the builder that creates it."""

from __future__ import annotations

from array import array
from collections import deque
from collections.abc import Iterable, Mapping, MutableSequence
from dataclasses import dataclass
from itertools import repeat
from typing import Any

_MAX_ARRAY_KEY = 0xFFFFFFFF  # largest item of an array("I")
_MAX_SHORT_TYPES = 0x10000  # edge type indices an array("H") holds
_NO_EDGE = -1  # stands for the edge index of a named edge not found yet


@dataclass(frozen=True, eq=False)
class GraphBase:
    """One immutable graph in compressed sparse row form.

    Attributes:
        ids: Node identifiers in node index order.
        index: Node index of each node identifier.
        node_keys: Property keys of each node, one shared tuple per
            distinct key set.
        node_cols: Node property values by property key and node index.
        out_off: Start of the outgoing slice of each node; length is
            node count + 1.
        out_dst: Target node index of each edge index.
        out_typ: Index into types of each edge index.
        out_key: Edge key of each edge index; a list when an edge key
            is too large for an array item.
        types: Edge types.
        in_off: Start of the incoming slice of each node.
        in_edge: Edge indices whose target is each node, in the order
            GraphBuilder.freeze gives them.
        edge_keys: Property keys of each edge index.
        edge_cols: Edge property values by property key and edge index.
    """

    ids: list[str]
    index: dict[str, int]
    node_keys: list[tuple[str, ...]]
    node_cols: dict[str, dict[int, Any]]
    out_off: array[int]
    out_dst: array[int]
    out_typ: array[int]
    out_key: MutableSequence[int]
    types: list[str]
    in_off: array[int]
    in_edge: array[int]
    edge_keys: list[tuple[str, ...]]
    edge_cols: dict[str, dict[int, Any]]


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


def _prefix_sums(counts: list[int]) -> array[int]:
    """Return the offsets array of a list of per-node counts."""
    offsets = array("q", [0]) * (len(counts) + 1)
    total = 0
    for i, c in enumerate(counts):
        offsets[i] = total
        total += c
    offsets[len(counts)] = total
    return offsets


class GraphBuilder:
    """Collect nodes and edges in file order and create a GraphBase."""

    def __init__(self) -> None:
        self.__ids: list[str] = []
        self.__index: dict[str, int] = {}
        self.__node_cols: dict[str, dict[int, Any]] = {}
        self.__src = array("q")
        self.__dst = array("q")
        self.__typ = array("H")
        # Edge key of each edge add_edge was given a key for.
        self.__key: dict[int, int] = {}
        self.__types: list[str] = []
        self.__type_index: dict[str, int] = {}
        self.__edge_cols: dict[str, dict[int, Any]] = {}
        self.__has_keys = False
        # Supplied incoming orders, per named edge type: the source node
        # indices, target node indices and positions of its named edges,
        # where the position counts named edges in call and source
        # order.
        self.__in: dict[str, tuple[array[int], array[int], array[int]]] = {}
        self.__in_count = 0

    def add_node(self, nid: str, props: Mapping[str, Any]) -> int:
        """Add a node, or merge props into the node with that id.

        Returns:
            The node index.
        """
        idx = self.__index.get(nid)
        if idx is None:
            idx = len(self.__ids)
            self.__ids.append(nid)
            self.__index[nid] = idx
        for key, value in props.items():
            col = self.__node_cols.get(key)
            if col is None:
                col = self.__node_cols[key] = {}
            col[idx] = value
        return idx

    def add_edge(
        self,
        src: str,
        dst: str,
        etype: str,
        props: Mapping[str, Any],
        key: int | None = None,
    ) -> None:
        """Record an edge; freeze assigns its edge key when key is None.

        Raises:
            KeyError: If src or dst names no added node.
        """
        sidx = self.__index[src]
        didx = self.__index[dst]
        tidx = self.__type_index.get(etype)
        if tidx is None:
            tidx = self.__add_type(etype)
        eidx = len(self.__src)
        self.__src.append(sidx)
        self.__dst.append(didx)
        self.__typ.append(tidx)
        if key is not None:
            self.__key[eidx] = key
            self.__has_keys = True
        if props:
            for name, value in props.items():
                col = self.__edge_cols.get(name)
                if col is None:
                    col = self.__edge_cols[name] = {}
                col[eidx] = value

    def __add_type(self, etype: str) -> int:
        """Return the index of a new edge type; the type indices of the
        edges move to wider items once the short ones no longer hold
        it."""
        tidx = self.__type_index[etype] = len(self.__types)
        self.__types.append(etype)
        if tidx == _MAX_SHORT_TYPES:
            self.__typ = array("q", self.__typ)
        return tidx

    def add_in_edges(self, dst: str, etype: str, srcs: Iterable[str]) -> None:
        """Record that the next incoming edges of dst are edges of
        etype from srcs, in that order.

        Raises:
            KeyError: If dst or a source names no added node; nothing
                is recorded then.
        """
        didx = self.__index[dst]
        index = self.__index
        sources = [index[s] for s in srcs]
        if not sources:
            return
        named = self.__in.get(etype)
        if named is None:
            named = self.__in[etype] = (array("q"), array("q"), array("q"))
        in_src, in_dst, in_pos = named
        count, start = len(sources), self.__in_count
        stop = self.__in_count = start + count
        in_src.extend(sources)
        in_dst.extend(repeat(didx, count))
        in_pos.extend(range(start, stop))

    def freeze(self) -> GraphBase:
        """Create the GraphBase.

        Precondition for the caller: no method of the builder is called
        after freeze. The GraphBase shares the node lists of the
        builder, and the builder does not check for a later call.

        Raises:
            ValueError: If two edges with the same source, target and
                edge type have the same recorded edge key, or
                add_in_edges names more edges from a source of an edge
                type than the target has.
        """
        nodes, edges = len(self.__ids), len(self.__src)
        # Source node index, target node index and edge type index of
        # each edge in addition order.
        added_src, added_dst, added_typ = self.__src, self.__dst, self.__typ
        out_counts = [0] * nodes
        in_counts = [0] * nodes
        for s in added_src:
            out_counts[s] += 1
        for d in added_dst:
            in_counts[d] += 1
        out_off = _prefix_sums(out_counts)
        in_off = _prefix_sums(in_counts)

        # Stable counting sort by source: new edge index of each edge.
        new_of = array("q", [0]) * edges
        fill = list(out_off[:nodes])
        for old, s in enumerate(added_src):
            new_of[old] = fill[s]
            fill[s] += 1
        old_of = array("q", [0]) * edges
        for old, new in enumerate(new_of):
            old_of[new] = old

        out_dst = array("q", map(added_dst.__getitem__, old_of))
        out_typ = array(added_typ.typecode, map(added_typ.__getitem__, old_of))
        out_key = self.__empty_keys(edges)
        if self.__has_keys:
            for node in range(nodes):
                slice_edges = range(out_off[node], out_off[node + 1])
                self.__assign_keys(slice_edges, old_of, (out_dst, out_typ), out_key)
        order: Iterable[int] = range(edges)
        if self.__in or not self.__has_keys:
            out_src = array("q", map(added_src.__getitem__, old_of))
            order = self.__match(out_src, out_dst, out_typ, out_key)
            del out_src

        # Stable counting sort by target, over the edges add_in_edges
        # names followed by the others in edge index order.
        in_edge = array("q", [0]) * edges
        fill = list(in_off[:nodes])
        for new in order:
            d = out_dst[new]
            in_edge[fill[d]] = new
            fill[d] += 1
        del order

        edge_cols = {
            name: {new_of[old]: value for old, value in col.items()}
            for name, col in self.__edge_cols.items()
        }
        return GraphBase(
            ids=self.__ids,
            index=self.__index,
            node_keys=_key_tuples(nodes, self.__node_cols),
            node_cols=self.__node_cols,
            out_off=out_off,
            out_dst=out_dst,
            out_typ=out_typ,
            out_key=out_key,
            types=self.__types,
            in_off=in_off,
            in_edge=in_edge,
            edge_keys=_key_tuples(edges, edge_cols),
            edge_cols=edge_cols,
        )

    def __match(
        self,
        out_src: array[int],
        out_dst: array[int],
        out_typ: array[int],
        out_key: MutableSequence[int],
    ) -> list[int]:
        # One edge type at a time, so the tables hold one edge type.
        nodes = len(self.__ids)
        # Edge indices of each edge type, in edge index order.
        by_type: list[array[int]] = [array("q") for _ in self.__types]
        appends = [group.append for group in by_type]
        for e, t in enumerate(out_typ):
            appends[t](e)
        named = [0] * self.__in_count
        rest: list[int] = []
        # Position, source and target of the first named edge with no
        # matching edge.
        missing = (self.__in_count, 0, 0)
        for etype, group in zip(self.__types, by_type):
            # Source and target form the key source * nodes + target.
            keys = [out_src[e] * nodes + out_dst[e] for e in group]
            # Edges of one key share their source, so the counting sort
            # by source keeps their addition order.
            first = dict(zip(reversed(keys), reversed(group)))
            # Key of parallel edges -> its other edges, in edge index
            # order.
            later: dict[int, deque[int]] = {}
            if len(first) < len(keys):
                for key, e in zip(keys, group):
                    if first[key] != e:
                        queue = later.get(key)
                        if queue is None:
                            later[key] = queue = deque()
                        queue.append(e)
                if not self.__has_keys:
                    for queue in later.values():
                        for k, e in enumerate(queue, 1):
                            out_key[e] = k
            del keys
            named_edges = self.__in.get(etype)
            if named_edges is not None:
                in_src, in_dst, in_pos = named_edges
                found = list(
                    map(
                        first.pop,
                        [s * nodes + d for s, d in zip(in_src, in_dst)],
                        repeat(_NO_EDGE, len(in_src)),
                    )
                )
                if _NO_EDGE in found:
                    for i, e in enumerate(found):
                        if e >= 0:
                            continue
                        queue = later.get(in_src[i] * nodes + in_dst[i])
                        if queue:
                            found[i] = queue.popleft()
                        elif in_pos[i] < missing[0]:
                            missing = (in_pos[i], in_src[i], in_dst[i])
                for pos, e in zip(in_pos, found):
                    named[pos] = e
            rest.extend(first.values())
            for queue in later.values():
                rest.extend(queue)
        for etype, (in_src, in_dst, in_pos) in self.__in.items():
            if etype not in self.__type_index and in_pos[0] < missing[0]:
                missing = (in_pos[0], in_src[0], in_dst[0])
        if missing[0] < self.__in_count:
            raise ValueError(
                f"add_in_edges names more edges from"
                f" '{self.__ids[missing[1]]}' to"
                f" '{self.__ids[missing[2]]}' of the named"
                " edge type than the base layer holds"
            )
        rest.sort()
        named.extend(rest)
        return named

    def __empty_keys(self, edges: int) -> MutableSequence[int]:
        """Return the edge key 0 for each edge index, in an array
        unless a recorded edge key is too large for its items."""
        if self.__key and max(self.__key.values()) > _MAX_ARRAY_KEY:
            return [0] * edges
        return array("I", [0]) * edges

    def __assign_keys(
        self,
        edges: range,
        old_of: array[int],
        targets: tuple[array[int], array[int]],
        out_key: MutableSequence[int],
    ) -> None:
        """Give the edges of one outgoing slice their edge keys: the
        recorded ones first, then the smallest free ones."""
        out_dst, out_typ = targets
        recorded = self.__key
        held: dict[tuple[int, int], set[int]] = {}
        # Edges with no recorded key, by target and edge type.
        free: dict[tuple[int, int], list[int]] = {}
        for e in edges:
            key = recorded.get(old_of[e])
            group = (out_dst[e], out_typ[e])
            if key is None:
                free.setdefault(group, []).append(e)
                continue
            used = held.setdefault(group, set())
            if key in used:
                raise self.__duplicate_key(old_of[e])
            used.add(key)
            out_key[e] = key
        _reserve_smallest_keys(free, held, out_key)

    def __duplicate_key(self, old: int) -> ValueError:
        """Return the error of an edge whose recorded key is held."""
        source, target = self.__ids[self.__src[old]], self.__ids[self.__dst[old]]
        key = self.__key[old]
        # A key of very many digits has no decimal text; it is left out.
        shown = f" {key}" if key <= _MAX_ARRAY_KEY else ""
        return ValueError(
            f"duplicate edge key{shown} from '{source}' to '{target}'"
            f" of type '{self.__types[self.__typ[old]]}'"
        )
