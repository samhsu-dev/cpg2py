"""Reader and writer of the JSON file of a storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc.base import GraphBuilder
from ._abc.storage import EdgeId


def read_storage(path: Path | str) -> Storage:
    # Reads a JSON file into a new storage; its errors are the JSON
    # entries of the load_storage docstring.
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
    return Storage(builder.freeze())


def _incoming_pairs(
    storage: Storage, nodes: list[str], edges: list[EdgeId]
) -> dict[str, list[list[str]]]:
    """[edge type, source] pairs of the incoming edges of each node
    whose incoming order differs from the order read_storage gives
    without pairs: by source position in nodes, then edges order."""
    position = {nid: i for i, nid in enumerate(nodes)}
    loaded: dict[str, list[tuple[int, str, str]]] = {}
    for src, dst, etype, _ in edges:
        loaded.setdefault(dst, []).append((position[src], etype, src))
    pairs: dict[str, list[list[str]]] = {}
    for dst, held in loaded.items():
        held.sort(key=lambda item: item[0])
        order = [[e[2], e[0]] for e in storage.in_edges(dst)]
        if order != [[etype, src] for _, etype, src in held]:
            pairs[dst] = order
    return pairs


def write_storage(storage: Storage, path: Path | str) -> None:
    # Writes a storage as a JSON file; its errors are those of the
    # save_json docstring.
    nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
    edges = list(storage.edges())
    payload: dict[str, Any] = {
        "nodes": nodes,
        "edges": [
            {
                "from": edge[0],
                "to": edge[1],
                "type": edge[2],
                "key": edge[3],
                "props": storage.edge_properties(edge),
            }
            for edge in edges
        ],
    }
    incoming = _incoming_pairs(storage, list(nodes), edges)
    if incoming:
        payload["incoming"] = incoming
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
