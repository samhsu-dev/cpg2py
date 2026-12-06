from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .._logger import get_logger

logger = get_logger(__name__)


class Storage:
    """Directed multigraph with several typed edges per node pair."""

    def __init__(self) -> None:
        """Initialize an empty directed graph."""
        self.__nodes: dict[str, dict[str, Any]] = {}
        self.__edges: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.__struct: dict[str, list[tuple[str, str, str]]] = {}

    # Graph structure

    def add_node(self, nid: str) -> bool:
        """Add a node to the graph.

        Args:
            nid: Node ID to add

        Returns:
            True if node was added, False if it already exists
        """
        nid = str(nid)
        if nid in self.__nodes:
            return False
        self.__nodes[nid] = {}
        self.__struct[nid] = []
        return True

    def contains_node(self, nid: str) -> bool:
        """Check if a node exists in the graph.

        Args:
            nid: Node ID to check

        Returns:
            True if node exists, False otherwise
        """
        nid = str(nid)
        return nid in self.__nodes

    def add_edge(self, eid: tuple[str, str, str]) -> bool:
        """Add a directed edge to the graph.

        Args:
            eid: Edge ID tuple (from_node, to_node, edge_type)

        Returns:
            True if the edge was added, False if it already exists or an
            end node is missing
        """
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        if eid in self.__edges:
            return False
        if eid[0] not in self.__nodes:
            return False
        if eid[1] not in self.__nodes:
            return False
        self.__edges[eid] = {}
        self.__struct[eid[0]].append(eid)
        self.__struct[eid[1]].append(eid)
        return True

    def contains_edge(self, eid: tuple[str, str, str]) -> bool:
        """Check if an edge exists in the graph."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        return eid in self.__edges

    def out_edges(self, nid: str) -> Iterable[tuple[str, str, str]]:
        """Return a list of outgoing edges from a given node."""
        nid = str(nid)
        return (eid for eid in self.__struct.get(nid, []) if eid[0] == nid)

    def in_edges(self, nid: str) -> Iterable[tuple[str, str, str]]:
        """Return a list of incoming edges to a given node."""
        nid = str(nid)
        return (eid for eid in self.__struct.get(nid, []) if eid[1] == nid)

    def successors(self, nid: str) -> Iterable[str]:
        """Return all successor nodes of a given node."""
        nid = str(nid)
        return (eid[1] for eid in self.__struct.get(nid, []) if eid[0] == nid)

    def predecessors(self, nid: str) -> Iterable[str]:
        """Return all predecessor nodes of a given node."""
        nid = str(nid)
        return (eid[0] for eid in self.__struct.get(nid, []) if eid[1] == nid)

    # Graph properties

    def set_node_props(self, node: str, props: dict[str, Any]) -> bool:
        """Set the properties of a node."""
        node = str(node)
        if node not in self.__nodes:
            return False
        prev_data: dict[str, Any] = self.__nodes[node]
        prev_data.update({str(k): v for k, v in props.items()})
        return True

    def get_node_props(self, node: str) -> dict[str, Any] | None:
        """Return the properties of a node."""
        node = str(node)
        return self.__nodes.get(node, None)

    def set_node_prop(self, node: str, key: str, value: Any) -> bool:
        """Set the properties of a node."""
        node, key = str(node), str(key)
        if node not in self.__nodes:
            return False
        self.__nodes[node][key] = value
        return True

    def get_node_prop(self, node: str, key: str) -> Any | None:
        """Return the properties of a node."""
        node, key = str(node), str(key)
        return self.__nodes.get(node, {}).get(key, None)

    def set_edge_props(self, eid: tuple[str, str, str], props: dict[str, Any]) -> bool:
        """Set the properties of an edge."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        if eid not in self.__edges:
            return False
        prev_data: dict[str, Any] = self.__edges[eid]
        prev_data.update({str(k): v for k, v in props.items()})
        return True

    def get_edge_props(self, eid: tuple[str, str, str]) -> dict[str, Any] | None:
        """Return the properties of an edge."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        return self.__edges.get(eid)

    def set_edge_prop(self, eid: tuple[str, str, str], key: str, value: Any) -> bool:
        """Set the properties of an edge."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        key = str(key)
        if eid not in self.__edges:
            return False
        self.__edges[eid][key] = value
        return True

    def get_edge_prop(self, eid: tuple[str, str, str], key: str) -> Any | None:
        """Return the properties of an edge."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        key = str(key)
        return self.__edges.get(eid, {}).get(key, None)

    def __repr__(self) -> str:
        """Return a string representation of the graph."""
        nodes, edges = len(list(self.__nodes)), len(list(self.__edges))
        return f"MultiDiGraph(nodes={nodes}, edges={edges})"

    # Graph contents

    def get_nodes(self) -> Iterable[str]:
        """Return a list of all nodes in the graph."""
        return self.__nodes.keys()

    def get_edges(self) -> Iterable[tuple[str, str, str]]:
        """Return a list of all edges in the graph."""
        return self.__edges.keys()

    def remove_node(self, nid: str) -> bool:
        """Remove a node and every edge whose source or target it is.

        Each removed edge also leaves the incidence list of its other
        endpoint.
        """
        nid = str(nid)
        if nid not in self.__nodes:
            return False
        self.__nodes.pop(nid)
        # A self-loop is listed twice; dict.fromkeys keeps one of each.
        for eid in dict.fromkeys(self.__struct.pop(nid, [])):
            self.__edges.pop(eid, None)
            for end in {eid[0], eid[1]} - {nid}:
                self.__struct[end].remove(eid)
        return True

    def remove_edge(self, eid: tuple[str, str, str]) -> bool:
        """Remove an edge from the graph."""
        eid = (str(eid[0]), str(eid[1]), str(eid[2]))
        if eid not in self.__edges:
            return False
        self.__struct[eid[0]].remove(eid)
        self.__struct[eid[1]].remove(eid)
        self.__edges.pop(eid)
        return True

    def save_json(self, path: Path | str) -> None:
        """Write the nodes, edges and properties to a UTF-8 JSON file.

        Args:
            path: File path (Path or str).

        Raises:
            OSError: If the file cannot be written.
            TypeError: If a property value is not JSON-serializable.
        """
        payload: dict[str, Any] = {
            "nodes": dict(self.__nodes),
            "edges": [
                {"from": eid[0], "to": eid[1], "type": eid[2], "props": props}
                for eid, props in self.__edges.items()
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def load_json(self, path: Path | str) -> None:
        """Replace the current graph with the contents of the JSON file.

        Clears existing nodes and edges, then loads nodes, edges, and
        their properties. Expects top-level keys "nodes" and "edges".

        Args:
            path: File path (Path or str).

        Raises:
            OSError: If the file cannot be read.
            ValueError: If the JSON lacks the "nodes" or "edges" key.
            KeyError: If an edge object lacks "from", "to", or "type".
        """
        with open(path, encoding="utf-8") as f:
            data: dict[str, Any] = json.load(f)
        if "nodes" not in data or "edges" not in data:
            raise ValueError("JSON must contain top-level 'nodes' and 'edges'")
        self.__nodes = {}
        self.__edges = {}
        self.__struct = {}
        nodes_data: dict[str, dict[str, Any]] = data["nodes"]
        for nid, props in nodes_data.items():
            nid_str = str(nid)
            self.__nodes[nid_str] = dict(props) if props else {}
            self.__struct[nid_str] = []
        for edge_obj in data["edges"]:
            from_nid = str(edge_obj["from"])
            to_nid = str(edge_obj["to"])
            etype = str(edge_obj["type"])
            props = edge_obj.get("props")
            if props is None:
                props = {}
            eid = (from_nid, to_nid, etype)
            if from_nid not in self.__nodes:
                self.__nodes[from_nid] = {}
                self.__struct[from_nid] = []
            if to_nid not in self.__nodes:
                self.__nodes[to_nid] = {}
                self.__struct[to_nid] = []
            self.__edges[eid] = dict(props)
            self.__struct[from_nid].append(eid)
            self.__struct[to_nid].append(eid)
