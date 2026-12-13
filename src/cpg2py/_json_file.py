"""Reader and writer of the JSON file of a storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc._edge_key import edge_key
from ._abc.base import GraphBase, GraphBuilder
from ._abc.storage import EdgeId
from ._decimal import decimal_int
from ._exceptions import FormatError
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
    """Read a JSON file into a new storage.

    Raises:
        FormatError: If the file breaks the JSON file layout; names
            the file and the broken element.
        OSError: If the file cannot be read.
    """
    try:
        return Storage(_build(_load(path)))
    except UnicodeDecodeError as error:
        raise FormatError(str(path), f"not UTF-8 text: {error}") from error
    except json.JSONDecodeError as error:
        raise FormatError(str(path), f"not JSON: {error}") from error
    except RecursionError as error:
        raise FormatError(str(path), "JSON values nested too deep") from error
    except ValueError as error:
        raise FormatError(str(path), str(error)) from error


def _build(data: Any) -> GraphBase:
    """Build the base layer from the parsed JSON text.

    A ValueError names the element that breaks the layout.
    """
    _check(data, dict, "the top-level value")
    for name in ("nodes", "edges"):
        if name not in data:
            raise ValueError(f'no top-level "{name}"')
    builder = GraphBuilder()
    for nid, props in _check(data["nodes"], dict, '"nodes"').items():
        if type(props) is not dict:
            _check(props, dict, f"node {nid!r}")
        builder.add_node(nid, props)
    for at, obj in enumerate(_check(data["edges"], list, '"edges"')):
        try:
            _add_edge(builder, obj)
        except ValueError as error:
            raise ValueError(f"edge {at}: {error}") from error
    _add_incoming(builder, data.get("incoming", {}))
    return builder.freeze()


def _check(value: Any, kind: type, what: str) -> Any:
    """Return value, a dict or a list as kind states."""
    if not isinstance(value, kind):
        wanted = "object" if kind is dict else "array"
        raise ValueError(f"{what} is no {wanted}: {type(value).__name__}")
    return value


def _text(value: Any, what: str) -> str:
    """Return the text of a string or of an integer."""
    if isinstance(value, str):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    kind = type(value).__name__
    raise ValueError(f"{what} is neither a string nor an integer: {kind}")


def _add_edge(builder: GraphBuilder, obj: Any) -> None:
    """Add the edge of one edge object and its two nodes.

    A value of the exact type the layout states, which is what the
    JSON parser gives for a well-formed file, skips the call that
    checks it or names what it breaks.
    """
    if type(obj) is not dict:
        _check(obj, dict, "the edge")
    try:
        src, dst, etype = obj["from"], obj["to"], obj["type"]
    except KeyError as error:
        raise ValueError(f'no "{error.args[0]}"') from None
    if not (type(src) is str and type(dst) is str and type(etype) is str):
        src, dst = _text(src, '"from"'), _text(dst, '"to"')
        etype = _text(etype, '"type"')
    builder.add_node(src, {})
    builder.add_node(dst, {})
    key = obj.get("key")
    props = obj.get("props", {})
    if type(props) is not dict:
        _check(props, dict, '"props"')
    builder.add_edge(src, dst, etype, props, None if key is None else edge_key(key))


def _add_incoming(builder: GraphBuilder, incoming: Any) -> None:
    """Record the incoming order that the "incoming" object states."""
    for dst, pairs in _check(incoming, dict, '"incoming"').items():
        what = f'"incoming" of node {dst!r}'
        try:
            _add_in_edges(builder, dst, _check(pairs, list, what))
        except KeyError as error:
            raise ValueError(f"{what} names the unknown node {error}") from error
        except ValueError as error:
            raise ValueError(f"{what}: {error}") from error


def _add_in_edges(builder: GraphBuilder, dst: str, pairs: list[Any]) -> None:
    """Record the incoming order of dst from [edge type, source] pairs.

    Call add_in_edges once per run of one edge type.
    """
    run: list[str] = []
    run_type = ""
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError("a pair is no array of two items")
        etype, src = _text(pair[0], "an edge type"), _text(pair[1], "a source")
        if run and etype != run_type:
            builder.add_in_edges(dst, run_type, run)
            run = []
        run_type = etype
        run.append(src)
    if run:
        builder.add_in_edges(dst, run_type, run)


def _incoming_pairs(
    storage: Storage, nodes: list[str], edges: list[EdgeId]
) -> dict[str, list[list[str]]]:
    """Return [edge type, source] pairs for incoming edges.

    Include only nodes whose incoming order differs from the order
    read_storage gives without pairs. That order follows source position
    in nodes, then the order in edges.
    """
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
    """Write a storage as a JSON file that read_storage reads.

    Raises:
        OSError: If the file cannot be written.
        TypeError: If a property value is not JSON-serializable.
    """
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
