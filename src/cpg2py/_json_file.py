"""Reader and writer of the JSON file of a storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc._edge_key import edge_key
from ._abc.base import GraphBuilder
from ._abc.storage import EdgeId
from ._decimal import decimal_int
from ._json_values import Serializing


def _long_int(text: str) -> int:
    """Return the int of a JSON integer of any number of digits."""
    if text.startswith("-"):
        return -decimal_int(text[1:])
    return decimal_int(text)


def _load(path: Path | str) -> Any:
    """Parse the JSON text of a file."""
    with open(path, encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            raise
        except ValueError:
            # int() refused an integer of very many digits; the second
            # pass converts every integer without that limit.
            f.seek(0)
            return json.load(f, parse_int=_long_int)


def read_storage(path: Path | str) -> Storage:
    data: dict[str, Any] = _load(path)
    if "nodes" not in data or "edges" not in data:
        raise ValueError("JSON must contain top-level 'nodes' and 'edges'")
    builder = GraphBuilder()
    nodes: dict[str, dict[str, Any] | None] = data["nodes"]
    for nid, props in nodes.items():
        builder.add_node(str(nid), _text_keys(props))
    for obj in data["edges"]:
        _add_edge(builder, obj)
    incoming: dict[str, list[list[str]]] = data.get("incoming") or {}
    for dst, pairs in incoming.items():
        _add_in_edges(builder, str(dst), pairs)
    return Storage(builder.freeze())


def _text_keys(props: dict[str, Any] | None) -> dict[str, Any]:
    """Return the properties of a JSON object under text keys."""
    return {str(k): v for k, v in (props or {}).items()}


def _add_edge(builder: GraphBuilder, obj: dict[str, Any]) -> None:
    """Add the edge of one edge object and its two nodes."""
    src, dst, etype = str(obj["from"]), str(obj["to"]), str(obj["type"])
    builder.add_node(src, {})
    builder.add_node(dst, {})
    key = obj.get("key")
    props = _text_keys(obj.get("props"))
    builder.add_edge(src, dst, etype, props, None if key is None else edge_key(key))


def _add_in_edges(builder: GraphBuilder, dst: str, pairs: list[list[str]]) -> None:
    """Record the incoming order of dst from its [edge type, source]
    pairs, with one add_in_edges call per run of one edge type."""
    run: list[str] = []
    run_type = ""
    for etype, src in pairs:
        if run and str(etype) != run_type:
            builder.add_in_edges(dst, run_type, run)
            run = []
        run_type = str(etype)
        run.append(str(src))
    if run:
        builder.add_in_edges(dst, run_type, run)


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
    with open(path, "w", encoding="utf-8") as f, Serializing():
        json.dump(payload, f, ensure_ascii=False, indent=2)
