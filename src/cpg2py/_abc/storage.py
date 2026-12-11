from __future__ import annotations

import json
from bisect import bisect_right
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, Tuple, Union

from .._logger import get_logger
from .base import GraphBase, GraphBuilder

logger = get_logger(__name__)

EdgeId = Tuple[str, str, str, int]
"""Edge identifier: (source, target, edge type, edge key)."""

_EdgeArg = Union[EdgeId, Tuple[str, str, str]]


def _edge_id(eid: _EdgeArg | tuple[Any, ...]) -> EdgeId:
    """Convert an edge identifier; a 3-tuple names edge key 0."""
    key = int(eid[3]) if len(eid) > 3 else 0
    return (str(eid[0]), str(eid[1]), str(eid[2]), key)


class Storage:
    """Directed multigraph of a base layer and a delta layer.

    The base layer is an immutable GraphBase; every change goes to the
    delta layer, and every read merges both.
    """

    def __init__(self, base: GraphBase | None = None) -> None:
        """Initialize a storage over base, or over an empty base."""
        self.__reset(base if base is not None else GraphBuilder().freeze())

    def __reset(self, base: GraphBase) -> None:
        self.__base = base
        self.__type_index = {t: i for i, t in enumerate(base.types)}
        self.__removed_nodes: set[int] = set()
        self.__node_props: dict[int, dict[str, Any]] = {}
        self.__added_nodes: dict[str, dict[str, Any]] = {}
        self.__removed_edges: set[int] = set()
        self.__edge_props: dict[int, dict[str, Any]] = {}
        self.__added_edges: dict[EdgeId, dict[str, Any]] = {}
        self.__added_out: dict[str, list[EdgeId]] = {}
        self.__added_in: dict[str, list[EdgeId]] = {}
        self.__changes = 0

    # Lookup

    def __base_node(self, nid: str) -> int | None:
        """Return the node index of a base node that is not removed."""
        idx = self.__base.index.get(nid)
        if idx is None or idx in self.__removed_nodes:
            return None
        return idx

    def __base_edge(self, eid: EdgeId) -> int | None:
        """Return the edge index of a base edge that is not removed."""
        src = self.__base_node(eid[0])
        dst = self.__base.index.get(eid[1])
        typ = self.__type_index.get(eid[2])
        if src is None or dst is None or typ is None:
            return None
        base = self.__base
        # Linear in the out-degree of the source
        # (design-storage.md Open Gaps).
        for e in range(base.out_off[src], base.out_off[src + 1]):
            if (
                base.out_dst[e] == dst
                and base.out_typ[e] == typ
                and base.out_key[e] == eid[3]
                and e not in self.__removed_edges
            ):
                return e
        return None

    def __base_edge_id(self, src: str, e: int) -> EdgeId:
        base = self.__base
        return (
            src,
            base.ids[base.out_dst[e]],
            base.types[base.out_typ[e]],
            base.out_key[e],
        )

    def __base_source(self, e: int) -> str:
        """Return the source node of an edge index."""
        return self.__base.ids[bisect_right(self.__base.out_off, e) - 1]

    # Graph structure

    def add_node(self, nid: str) -> bool:
        """Add a node with no properties.

        Returns:
            True if the node was added, False if it exists.
        """
        nid = str(nid)
        if self.contains_node(nid):
            return False
        self.__added_nodes[nid] = {}
        self.__changes += 1
        return True

    def contains_node(self, nid: str) -> bool:
        """Return whether the node exists."""
        nid = str(nid)
        return nid in self.__added_nodes or self.__base_node(nid) is not None

    def add_edge(self, eid: _EdgeArg) -> bool:
        """Add an edge with no properties.

        Args:
            eid: Edge identifier; a 3-tuple names edge key 0.

        Returns:
            True if the edge was added, False if it exists or its source
            or target is not a node.
        """
        edge = _edge_id(eid)
        if self.contains_edge(edge):
            return False
        if not self.contains_node(edge[0]) or not self.contains_node(edge[1]):
            return False
        self.__added_edges[edge] = {}
        self.__added_out.setdefault(edge[0], []).append(edge)
        self.__added_in.setdefault(edge[1], []).append(edge)
        self.__changes += 1
        return True

    def new_edge(self, src: str, dst: str, etype: str) -> EdgeId | None:
        """Add an edge under the smallest free edge key of its triple.

        Returns:
            The new edge identifier, or None if the source or target is
            not a node.
        """
        src, dst, etype = str(src), str(dst), str(etype)
        if not self.contains_node(src) or not self.contains_node(dst):
            return None
        held = {e[3] for e in self.out_edges(src) if e[1] == dst and e[2] == etype}
        key = 0
        while key in held:
            key += 1
        edge = (src, dst, etype, key)
        self.add_edge(edge)
        return edge

    def contains_edge(self, eid: _EdgeArg) -> bool:
        """Return whether the edge exists."""
        edge = _edge_id(eid)
        return edge in self.__added_edges or self.__base_edge(edge) is not None

    def out_edges(self, nid: str) -> Iterable[EdgeId]:
        """Yield the edges whose source is nid, base edges first."""
        nid = str(nid)
        return self.__out_edges(nid)

    def __out_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self.__base_node(nid)
        if idx is not None:
            base = self.__base
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                if e not in self.__removed_edges:
                    yield self.__base_edge_id(nid, e)
        yield from self.__added_out.get(nid, ())

    def in_edges(self, nid: str) -> Iterable[EdgeId]:
        """Yield the edges whose target is nid, base edges first."""
        nid = str(nid)
        return self.__in_edges(nid)

    def __in_edges(self, nid: str) -> Iterator[EdgeId]:
        idx = self.__base_node(nid)
        if idx is not None:
            base = self.__base
            for e in base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]:
                if e not in self.__removed_edges:
                    yield self.__base_edge_id(self.__base_source(e), e)
        yield from self.__added_in.get(nid, ())

    def successors(self, nid: str) -> Iterable[str]:
        """Yield the target of each outgoing edge of nid."""
        return (eid[1] for eid in self.out_edges(nid))

    def predecessors(self, nid: str) -> Iterable[str]:
        """Yield the source of each incoming edge of nid."""
        return (eid[0] for eid in self.in_edges(nid))

    def node_count(self) -> int:
        """Return the number of nodes."""
        base_nodes = len(self.__base.ids) - len(self.__removed_nodes)
        return base_nodes + len(self.__added_nodes)

    def edge_count(self) -> int:
        """Return the number of edges."""
        base_edges = len(self.__base.out_dst) - len(self.__removed_edges)
        return base_edges + len(self.__added_edges)

    # Graph properties

    def __props(
        self,
        idx: int,
        changed: dict[int, dict[str, Any]],
        keys: list[tuple[str, ...]],
        cols: dict[str, dict[int, Any]],
    ) -> dict[str, Any]:
        """Return the current property dictionary of a base element."""
        props = changed.get(idx)
        if props is not None:
            return props
        return {key: cols[key][idx] for key in keys[idx]}

    def __writable_node(self, node: str) -> dict[str, Any] | None:
        """Return the delta dict of a node, copying base props."""
        props = self.__added_nodes.get(node)
        if props is not None:
            return props
        idx = self.__base_node(node)
        if idx is None:
            return None
        base = self.__base
        props = self.__props(idx, self.__node_props, base.node_keys, base.node_cols)
        self.__node_props[idx] = props
        return props

    def __writable_edge(self, edge: EdgeId) -> dict[str, Any] | None:
        """Return the delta dict of an edge, copying base props."""
        props = self.__added_edges.get(edge)
        if props is not None:
            return props
        idx = self.__base_edge(edge)
        if idx is None:
            return None
        base = self.__base
        props = self.__props(idx, self.__edge_props, base.edge_keys, base.edge_cols)
        self.__edge_props[idx] = props
        return props

    def set_node_props(self, node: str, props: dict[str, Any]) -> bool:
        """Merge props into the node's dictionary.

        Returns:
            True if merged, False if the node is absent.
        """
        target = self.__writable_node(str(node))
        if target is None:
            return False
        target.update({str(k): v for k, v in props.items()})
        return True

    def get_node_props(self, node: str) -> dict[str, Any] | None:
        """Return a new dictionary of the node's properties, or None."""
        node = str(node)
        props = self.__added_nodes.get(node)
        if props is not None:
            return dict(props)
        idx = self.__base_node(node)
        if idx is None:
            return None
        base = self.__base
        return dict(
            self.__props(idx, self.__node_props, base.node_keys, base.node_cols)
        )

    def set_node_prop(self, node: str, key: str, value: Any) -> bool:
        """Set one node property.

        Returns:
            True if set, False if the node is absent.
        """
        target = self.__writable_node(str(node))
        if target is None:
            return False
        target[str(key)] = value
        return True

    def get_node_prop(self, node: str, key: str) -> Any | None:
        """Return one node property; None if node or key is absent."""
        node, key = str(node), str(key)
        props = self.__added_nodes.get(node)
        if props is not None:
            return props.get(key)
        idx = self.__base_node(node)
        if idx is None:
            return None
        changed = self.__node_props.get(idx)
        if changed is not None:
            return changed.get(key)
        return self.__base.node_cols.get(key, {}).get(idx)

    def set_edge_props(self, eid: _EdgeArg, props: dict[str, Any]) -> bool:
        """Merge props into the edge's dictionary.

        Returns:
            True if merged, False if the edge is absent.
        """
        target = self.__writable_edge(_edge_id(eid))
        if target is None:
            return False
        target.update({str(k): v for k, v in props.items()})
        return True

    def get_edge_props(self, eid: _EdgeArg) -> dict[str, Any] | None:
        """Return a new dictionary of the edge's properties, or None."""
        edge = _edge_id(eid)
        props = self.__added_edges.get(edge)
        if props is not None:
            return dict(props)
        idx = self.__base_edge(edge)
        if idx is None:
            return None
        base = self.__base
        return dict(
            self.__props(idx, self.__edge_props, base.edge_keys, base.edge_cols)
        )

    def set_edge_prop(self, eid: _EdgeArg, key: str, value: Any) -> bool:
        """Set one edge property.

        Returns:
            True if set, False if the edge is absent.
        """
        target = self.__writable_edge(_edge_id(eid))
        if target is None:
            return False
        target[str(key)] = value
        return True

    def get_edge_prop(self, eid: _EdgeArg, key: str) -> Any | None:
        """Return one edge property; None if edge or key is absent."""
        edge, key = _edge_id(eid), str(key)
        props = self.__added_edges.get(edge)
        if props is not None:
            return props.get(key)
        idx = self.__base_edge(edge)
        if idx is None:
            return None
        changed = self.__edge_props.get(idx)
        if changed is not None:
            return changed.get(key)
        return self.__base.edge_cols.get(key, {}).get(idx)

    def __repr__(self) -> str:
        """Return a string representation of the graph."""
        return f"MultiDiGraph(nodes={self.node_count()}, edges={self.edge_count()})"

    # Graph contents

    def __check(self, started: int) -> None:
        if self.__changes != started:
            raise RuntimeError("storage changed during iteration")

    def get_nodes(self) -> Iterable[str]:
        """Yield the base nodes, then the added nodes.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self.__nodes(self.__changes)

    def __nodes(self, started: int) -> Iterator[str]:
        removed = self.__removed_nodes
        for idx, nid in enumerate(self.__base.ids):
            self.__check(started)
            if idx not in removed:
                yield nid
        for nid in self.__added_nodes:
            self.__check(started)
            yield nid

    def get_edges(self) -> Iterable[EdgeId]:
        """Yield the base edges, then the added edges.

        Raises:
            RuntimeError: On the next item after a node or edge was
                added or removed.
        """
        return self.__edges(self.__changes)

    def __edges(self, started: int) -> Iterator[EdgeId]:
        base = self.__base
        removed = self.__removed_edges
        for idx, nid in enumerate(base.ids):
            for e in range(base.out_off[idx], base.out_off[idx + 1]):
                self.__check(started)
                if e not in removed:
                    yield self.__base_edge_id(nid, e)
        for edge in self.__added_edges:
            self.__check(started)
            yield edge

    def remove_node(self, nid: str) -> bool:
        """Remove a node, its properties and every edge incident to it.

        Returns:
            True if the node was removed, False if it is absent.
        """
        nid = str(nid)
        if self.__added_nodes.pop(nid, None) is None:
            idx = self.__base_node(nid)
            if idx is None:
                return False
            self.__remove_base_node(idx)
        for edge in list(self.__added_out.get(nid, ())):
            self.__remove_added_edge(edge)
        for edge in list(self.__added_in.get(nid, ())):
            self.__remove_added_edge(edge)
        self.__changes += 1
        return True

    def __remove_base_node(self, idx: int) -> None:
        base = self.__base
        self.__removed_nodes.add(idx)
        self.__node_props.pop(idx, None)
        incident = [*range(base.out_off[idx], base.out_off[idx + 1])]
        incident += base.in_edge[base.in_off[idx] : base.in_off[idx + 1]]
        for e in incident:
            self.__removed_edges.add(e)
            self.__edge_props.pop(e, None)

    def __remove_added_edge(self, edge: EdgeId) -> None:
        del self.__added_edges[edge]
        self.__added_out[edge[0]].remove(edge)
        self.__added_in[edge[1]].remove(edge)

    def remove_edge(self, eid: _EdgeArg) -> bool:
        """Remove an edge; the edge keys of the other edges stay.

        Returns:
            True if the edge was removed, False if it is absent.
        """
        edge = _edge_id(eid)
        if edge in self.__added_edges:
            self.__remove_added_edge(edge)
        else:
            idx = self.__base_edge(edge)
            if idx is None:
                return False
            self.__removed_edges.add(idx)
            self.__edge_props.pop(idx, None)
        self.__changes += 1
        return True

    # Persistence

    def save_json(self, path: Path | str) -> None:
        """Write the nodes, edges and properties to a UTF-8 JSON file.

        "incoming" lists the incoming order of each node whose order
        load_json would not give back from "nodes" and "edges" alone.

        Raises:
            OSError: If the file cannot be written.
            TypeError: If a property value is not JSON-serializable.
        """
        nodes = {nid: self.get_node_props(nid) for nid in self.get_nodes()}
        edges = list(self.get_edges())
        payload: dict[str, Any] = {
            "nodes": nodes,
            "edges": [
                {
                    "from": edge[0],
                    "to": edge[1],
                    "type": edge[2],
                    "key": edge[3],
                    "props": self.get_edge_props(edge),
                }
                for edge in edges
            ],
        }
        incoming = self.__incoming_pairs(list(nodes), edges)
        if incoming:
            payload["incoming"] = incoming
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def __incoming_pairs(
        self, nodes: list[str], edges: list[EdgeId]
    ) -> dict[str, list[list[str]]]:
        """[edge type, source] pairs of the incoming edges of each node
        whose incoming order differs from the order load_json gives
        without pairs: by source position in nodes, then edges order."""
        position = {nid: i for i, nid in enumerate(nodes)}
        loaded: dict[str, list[tuple[int, str, str]]] = {}
        for src, dst, etype, _ in edges:
            loaded.setdefault(dst, []).append((position[src], etype, src))
        pairs: dict[str, list[list[str]]] = {}
        for dst, held in loaded.items():
            held.sort(key=lambda item: item[0])
            order = [[e[2], e[0]] for e in self.in_edges(dst)]
            if order != [[etype, src] for _, etype, src in held]:
                pairs[dst] = order
        return pairs

    def load_json(self, path: Path | str) -> None:
        """Replace the graph with the contents of a JSON file.

        On an error the storage stays unchanged.

        Raises:
            OSError: If the file cannot be read.
            ValueError: If the text is not JSON, lacks "nodes" or
                "edges", names one edge identifier twice, or an
                "incoming" pair names an edge the file lacks.
            KeyError: If an edge object lacks "from", "to" or "type",
                or an "incoming" pair names an unknown node.
        """
        with open(path, encoding="utf-8") as f:
            data: dict[str, Any] = json.load(f)
        if "nodes" not in data or "edges" not in data:
            raise ValueError("JSON must contain top-level 'nodes' and 'edges'")
        builder = GraphBuilder()
        nodes: dict[str, dict[str, Any] | None] = data["nodes"]
        for nid, props in nodes.items():
            builder.add_node(str(nid), {str(k): v for k, v in (props or {}).items()})
        for obj in data["edges"]:
            src, dst, etype = str(obj["from"]), str(obj["to"]), str(obj["type"])
            builder.add_node(src, {})
            builder.add_node(dst, {})
            key = obj.get("key")
            props = {str(k): v for k, v in (obj.get("props") or {}).items()}
            builder.add_edge(src, dst, etype, props, None if key is None else int(key))
        incoming: dict[str, list[list[str]]] = data.get("incoming") or {}
        for dst, pairs in incoming.items():
            # One add_in_edges call per run of pairs of one edge type.
            run: list[str] = []
            run_type = ""
            for etype, src in pairs:
                if run and str(etype) != run_type:
                    builder.add_in_edges(str(dst), run_type, run)
                    run = []
                run_type = str(etype)
                run.append(str(src))
            if run:
                builder.add_in_edges(str(dst), run_type, run)
        self.__reset(builder.freeze())
