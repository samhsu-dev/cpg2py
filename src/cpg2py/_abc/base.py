"""Immutable base layer of a storage and the builder that creates it."""

from __future__ import annotations

from array import array
from collections.abc import Iterable, Mapping
from itertools import repeat
from typing import Any

from ._freeze import freeze
from ._graph_base import GraphBase as GraphBase
from ._recorded import Recorded

_MAX_SHORT_TYPES = 0x10000  # edge type indices an array("H") holds


class GraphBuilder:
    """Collect nodes and edges in file order and create a GraphBase."""

    def __init__(self) -> None:
        self._ids: list[str] = []
        self._index: dict[str, int] = {}
        self._node_cols: dict[str, dict[int, Any]] = {}
        self._src = array("q")
        self._dst = array("q")
        self._typ = array("H")
        # Edge key of each edge add_edge was given a key for.
        self._key: dict[int, int] = {}
        self._types: list[str] = []
        self._type_index: dict[str, int] = {}
        self._edge_cols: dict[str, dict[int, Any]] = {}
        # Supplied incoming orders, per named edge type: the source node
        # indices, target node indices and positions of its named edges,
        # where the position counts named edges in call and source
        # order.
        self._in: dict[str, tuple[array[int], array[int], array[int]]] = {}
        self._in_count = 0

    def add_node(self, nid: str, props: Mapping[str, Any]) -> int:
        """Add a node, or merge props into the node with that id.

        Returns:
            The node index.
        """
        idx = self._index.get(nid)
        if idx is None:
            idx = len(self._ids)
            self._ids.append(nid)
            self._index[nid] = idx
        for key, value in props.items():
            col = self._node_cols.get(key)
            if col is None:
                col = self._node_cols[key] = {}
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
        sidx = self._index[src]
        didx = self._index[dst]
        tidx = self._type_index.get(etype)
        if tidx is None:
            tidx = self._add_type(etype)
        eidx = len(self._src)
        self._src.append(sidx)
        self._dst.append(didx)
        self._typ.append(tidx)
        if key is not None:
            self._key[eidx] = key
        if props:
            for name, value in props.items():
                col = self._edge_cols.get(name)
                if col is None:
                    col = self._edge_cols[name] = {}
                col[eidx] = value

    def _add_type(self, etype: str) -> int:
        """Return the index of a new edge type.

        Move the type indices of the edges to wider items when the short
        ones can no longer hold the index.
        """
        tidx = self._type_index[etype] = len(self._types)
        self._types.append(etype)
        if tidx == _MAX_SHORT_TYPES:
            self._typ = array("q", self._typ)
        return tidx

    def add_in_edges(self, dst: str, etype: str, srcs: Iterable[str]) -> None:
        """Record the next incoming edges of dst.

        The edges have edge type etype and follow the order of srcs.

        Raises:
            KeyError: If dst or a source names no added node; nothing
                is recorded then.
        """
        didx = self._index[dst]
        index = self._index
        sources = [index[s] for s in srcs]
        if not sources:
            return
        named = self._in.get(etype)
        if named is None:
            named = self._in[etype] = (array("q"), array("q"), array("q"))
        in_src, in_dst, in_pos = named
        count, start = len(sources), self._in_count
        stop = self._in_count = start + count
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
        return freeze(
            Recorded(
                ids=self._ids,
                index=self._index,
                node_cols=self._node_cols,
                src=self._src,
                dst=self._dst,
                typ=self._typ,
                keys=self._key,
                types=self._types,
                edge_cols=self._edge_cols,
                named_in=self._in,
                named_count=self._in_count,
            )
        )
