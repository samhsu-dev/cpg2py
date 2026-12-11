"""Immutable base layer of a storage and the builder that creates it."""

from __future__ import annotations

from array import array
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

_NO_KEY = -1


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
        out_key: Edge key of each edge index.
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
    out_key: array[int]
    types: list[str]
    in_off: array[int]
    in_edge: array[int]
    edge_keys: list[tuple[str, ...]]
    edge_cols: dict[str, dict[int, Any]]


def _key_tuples(
    count: int, cols: Mapping[str, Mapping[int, Any]]
) -> list[tuple[str, ...]]:
    """Return the property key tuple of each index, shared if equal."""
    held: dict[int, list[str]] = {}
    for key, col in cols.items():
        for idx in col:
            held.setdefault(idx, []).append(key)
    shared: dict[tuple[str, ...], tuple[str, ...]] = {}
    result: list[tuple[str, ...]] = [()] * count
    for idx, keys in held.items():
        tup = tuple(keys)
        result[idx] = shared.setdefault(tup, tup)
    return result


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
        self.__key = array("q")
        self.__types: list[str] = []
        self.__type_index: dict[str, int] = {}
        self.__edge_cols: dict[str, dict[int, Any]] = {}
        self.__has_keys = False
        # Supplied incoming orders: the source node index of each named
        # edge, and the target, end in __in_src and edge type of each
        # add_in_edges call.
        self.__in_src = array("q")
        self.__in_runs = array("q")
        self.__in_types: list[str] = []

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
            tidx = self.__type_index[etype] = len(self.__types)
            self.__types.append(etype)
        eidx = len(self.__src)
        self.__src.append(sidx)
        self.__dst.append(didx)
        self.__typ.append(tidx)
        if key is None:
            self.__key.append(_NO_KEY)
        else:
            self.__key.append(key)
            self.__has_keys = True
        for name, value in props.items():
            col = self.__edge_cols.get(name)
            if col is None:
                col = self.__edge_cols[name] = {}
            col[eidx] = value

    def add_in_edges(self, dst: str, etype: str, srcs: Iterable[str]) -> None:
        """Record that the next incoming edges of dst are edges of
        etype from srcs, in that order.

        Raises:
            KeyError: If dst or a source names no added node; nothing
                is recorded then.
        """
        didx = self.__index[dst]
        sources = [self.__index[s] for s in srcs]
        if not sources:
            return
        self.__in_src.extend(sources)
        self.__in_runs.extend((didx, len(self.__in_src)))
        self.__in_types.append(etype)

    def freeze(self) -> GraphBase:
        """Create the GraphBase; the builder is not used afterwards.

        Raises:
            ValueError: If a recorded edge key is held by an earlier
                edge with the same source, target and edge type, or
                add_in_edges names more edges from a source of an edge
                type than the target has.
        """
        nodes, edges = len(self.__ids), len(self.__src)
        out_counts = [0] * nodes
        in_counts = [0] * nodes
        for s in self.__src:
            out_counts[s] += 1
        for d in self.__dst:
            in_counts[d] += 1
        out_off = _prefix_sums(out_counts)
        in_off = _prefix_sums(in_counts)

        # Stable counting sort by source: new edge index of each edge.
        new_of = array("q", [0]) * edges
        fill = list(out_off[:nodes])
        for old, s in enumerate(self.__src):
            new_of[old] = fill[s]
            fill[s] += 1
        old_of = array("q", [0]) * edges
        for old, new in enumerate(new_of):
            old_of[new] = old

        out_dst = array("q", (self.__dst[o] for o in old_of))
        out_typ = array("H", (self.__typ[o] for o in old_of))
        out_key = array("I", [0]) * edges
        for node in range(nodes):
            self.__assign_keys(
                out_off[node], out_off[node + 1], old_of, out_dst, out_typ, out_key
            )

        # Stable counting sort by target over the new edge order.
        in_edge = array("q", [0]) * edges
        fill = list(in_off[:nodes])
        for new, d in enumerate(out_dst):
            in_edge[fill[d]] = new
            fill[d] += 1
        if self.__in_runs:
            self.__order_in_edges(in_off, in_edge, old_of, out_typ)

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

    def __order_in_edges(
        self,
        in_off: array[int],
        in_edge: array[int],
        old_of: array[int],
        out_typ: array[int],
    ) -> None:
        """Put the edges add_in_edges named first in each incoming
        slice, in call and source order; the others keep edge index
        order after them."""
        runs, src, in_src = self.__in_runs, self.__src, self.__in_src
        # A source index and an edge type index form the key
        # source * ntypes + edge type; edge type -1 is a type no edge
        # has.
        ntypes = len(self.__types)
        by_node: dict[int, list[tuple[int, int, int]]] = {}
        start = 0
        for r, etype in enumerate(self.__in_types):
            node, end = runs[2 * r], runs[2 * r + 1]
            typ = self.__type_index.get(etype, -1)
            by_node.setdefault(node, []).append((typ, start, end))
            start = end
        for node, node_runs in by_node.items():
            lo, hi = in_off[node], in_off[node + 1]
            edges = in_edge[lo:hi]
            # Key -> its edges, in edge index order.
            queues: dict[int, deque[int]] = {}
            for e in edges:
                key = src[old_of[e]] * ntypes + out_typ[e]
                queue = queues.get(key)
                if queue is None:
                    queues[key] = deque((e,))
                else:
                    queue.append(e)
            named: set[int] = set()
            at = lo
            for typ, first, end in node_runs:
                for i in range(first, end):
                    queue = queues.get(in_src[i] * ntypes + typ) if typ >= 0 else None
                    if not queue:
                        raise ValueError(
                            f"add_in_edges names more edges from"
                            f" '{self.__ids[in_src[i]]}' to"
                            f" '{self.__ids[node]}' of the named edge type"
                            " than the base layer holds"
                        )
                    e = queue.popleft()
                    named.add(e)
                    in_edge[at] = e
                    at += 1
            if at == hi:
                continue
            for e in edges:
                if e not in named:
                    in_edge[at] = e
                    at += 1

    def __assign_keys(
        self,
        start: int,
        stop: int,
        old_of: array[int],
        out_dst: array[int],
        out_typ: array[int],
        out_key: array[int],
    ) -> None:
        """Give the edges of one outgoing slice their edge keys."""
        if not self.__has_keys:
            counts: dict[tuple[int, int], int] = {}
            for e in range(start, stop):
                pair = (out_dst[e], out_typ[e])
                out_key[e] = counts.get(pair, 0)
                counts[pair] = out_key[e] + 1
            return
        held: dict[tuple[int, int], set[int]] = {}
        for e in range(start, stop):
            used = held.setdefault((out_dst[e], out_typ[e]), set())
            key = self.__key[old_of[e]]
            if key == _NO_KEY:
                key = 0
                while key in used:
                    key += 1
            elif key in used:
                src = self.__ids[self.__src[old_of[e]]]
                raise ValueError(
                    f"duplicate edge key {key} from '{src}'"
                    f" to '{self.__ids[out_dst[e]]}' of type"
                    f" '{self.__types[out_typ[e]]}'"
                )
            used.add(key)
            out_key[e] = key
