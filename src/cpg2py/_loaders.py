"""Load a Storage from any graph file format and a CpgGraph from a
phpjoern CSV pair.

Also writes a Storage back as a JSON file, as the phpjoern CSV pair or
as a flatgraph file.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from csv import DictReader, writer
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc.base import GraphBuilder
from ._abc.storage import EdgeId
from ._cpg import CpgGraph
from ._formats import GraphFormat, JoernSchema, detect_format, read_graph
from ._formats.flatgraph import FlatgraphWriter
from ._formats.schema import schema_or_bundled
from ._logger import get_logger

logger = get_logger()

_NODE_ID_COLUMN = "id:int"
_EDGE_ID_COLUMNS = ("start", "end", "type")
_KEY_COLUMN = "key:int"


def _edge_column(row: Mapping[str, str | None], name: str) -> str:
    """Return the text of an edge column, by plain or ``:str`` header.

    Args:
        row: One edge CSV row, keyed by header.
        name: The plain header: ``start``, ``end`` or ``type``.

    Returns:
        The cell under ``name``, else the cell under ``name:str``,
        converted with ``str()``; ``"None"`` when the row has neither.
    """
    value = row.get(name)
    if value is None:
        value = row.get(f"{name}:str")
    return str(value)


def _read_json(path: Path | str) -> Storage:
    """Read a JSON file into a new storage.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If the text is not JSON, lacks "nodes" or "edges",
            names one edge identifier twice, or an "incoming" pair
            names an edge the file lacks.
        KeyError: If an edge object lacks "from", "to" or "type", or an
            "incoming" pair names an unknown node.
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
    return Storage(builder.freeze())


def _incoming_pairs(
    storage: Storage, nodes: list[str], edges: list[EdgeId]
) -> dict[str, list[list[str]]]:
    """[edge type, source] pairs of the incoming edges of each node
    whose incoming order differs from the order _read_json gives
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


def save_json(storage: Storage, path: Path | str) -> None:
    """Write a storage as a UTF-8 JSON file that load_storage reads.

    "incoming" lists the incoming order of each node whose order the
    file would not give back from "nodes" and "edges" alone.

    Args:
        storage: Graph to write; left unchanged.
        path: JSON file, replaced if present.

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
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def _read_phpjoern_csv(nodes: Path | str, edges: Path | str) -> Storage:
    """Read a phpjoern CSV pair into a new storage.

    Logs one warning for each node row whose node exists, each source
    or target no node row named, and each edge row whose edge exists.

    Raises:
        OSError: If a file cannot be read.
    """
    storage = Storage()
    with open(nodes, encoding="utf-8", newline="") as node_file:
        for node_props in DictReader(node_file, delimiter="\t"):
            nid = node_props.get(_NODE_ID_COLUMN)
            if nid is None:
                nid = node_props.get("id")
            if nid is None:
                continue
            if not storage.add_node(nid):
                logger.warning("Node %s already exists in the graph", nid)
            storage.set_node_properties(nid, node_props)
    with open(edges, encoding="utf-8", newline="") as edge_file:
        for edge_props in DictReader(edge_file, delimiter="\t"):
            source = _edge_column(edge_props, "start")
            target = _edge_column(edge_props, "end")
            key_cell = edge_props.pop(_KEY_COLUMN, None)
            edge_id = (
                source,
                target,
                _edge_column(edge_props, "type"),
                int(key_cell) if key_cell else 0,
            )
            for node_id in (source, target):
                if storage.add_node(node_id):
                    logger.warning("Node %s does not exist", node_id)
            if storage.contains_edge(edge_id):
                logger.warning(
                    "Edge %s -> %s already exists in the graph", source, target
                )
            edge_id = storage.add_edge(*edge_id)
            storage.set_edge_properties(edge_id, edge_props)
    return storage


def load_cpg_graph(nodes: Path | str, edges: Path | str) -> CpgGraph:
    """Load a phpjoern CSV pair into a CpgGraph.

    Each duplicate node row, duplicate edge row and source or target
    that no node row named logs one warning to the logger "cpg2py".

    Args:
        nodes: The node file.
        edges: The edge file.

    Raises:
        OSError: If a file cannot be read.
    """
    return CpgGraph(_read_phpjoern_csv(nodes, edges))


def _cell(value: Any) -> str:
    """Return the CSV cell text of a property value.

    Raises:
        TypeError: If the value is not JSON-serializable.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):  # bool is an int
        return str(value)
    return json.dumps(value)


def _cells(props: Mapping[str, Any], names: list[str]) -> list[str]:
    """Return the cell text of the property under each name."""
    return [_cell(props.get(name)) for name in names]


def _check_ids(props: Mapping[str, Any], ids: Mapping[str, str], owner: str) -> None:
    """Check identifier properties and the cell text of every value.

    Raises:
        ValueError: If an identifier property differs from its part.
        TypeError: If a value is not JSON-serializable.
    """
    for key, value in props.items():
        text = _cell(value)
        if key in ids and value is not None and text != ids[key]:
            raise ValueError(f"{owner} property '{key}' is '{text}', not '{ids[key]}'")


def _edge_ids(eid: EdgeId) -> dict[str, str]:
    """Return the identifier column texts of an edge."""
    return {"start": eid[0], "end": eid[1], "type": eid[2], _KEY_COLUMN: str(eid[3])}


def _write_rows(path: Path | str, header: list[str], rows: Iterable[list[str]]) -> None:
    """Write a header row and rows as one tab-separated UTF-8 file."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        out = writer(file, delimiter="\t", lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def save_tsv(storage: Storage, nodes: Path | str, edges: Path | str) -> None:
    """Write a storage as the tab-separated node and edge files.

    load_cpg_graph reads the two files back with the same nodes, edges
    and edge keys; property values come back as text.

    Args:
        storage: Graph to write; left unchanged.
        nodes: Node file, replaced if present.
        edges: Edge file, replaced if present.

    Raises:
        ValueError: If an identifier property differs from its part.
        TypeError: If a property value is not JSON-serializable.
        OSError: If a file cannot be written.
    """
    # Pass 1 checks every value and collects the headers, so that an
    # error leaves both files unopened.
    node_cols: dict[str, None] = {}
    for nid in storage.nodes():
        props = storage.node_properties(nid)
        _check_ids(props, {_NODE_ID_COLUMN: nid}, f"node '{nid}'")
        node_cols.update(dict.fromkeys(props))
    node_cols.pop(_NODE_ID_COLUMN, None)

    edge_cols: dict[str, None] = {}
    keyed = False
    for eid in storage.edges():
        props = storage.edge_properties(eid)
        _check_ids(props, _edge_ids(eid), f"edge {eid}")
        edge_cols.update(dict.fromkeys(props))
        keyed = keyed or eid[3] != 0
    keyed = keyed or _KEY_COLUMN in edge_cols
    for name in (*_EDGE_ID_COLUMNS, _KEY_COLUMN):
        edge_cols.pop(name, None)

    node_rest = list(node_cols)
    _write_rows(
        nodes,
        [_NODE_ID_COLUMN, *node_rest],
        (
            [nid, *_cells(storage.node_properties(nid), node_rest)]
            for nid in storage.nodes()
        ),
    )
    edge_rest = list(edge_cols)
    id_count = 4 if keyed else 3
    _write_rows(
        edges,
        [*_EDGE_ID_COLUMNS, *((_KEY_COLUMN,) if keyed else ()), *edge_rest],
        (
            [
                *(str(part) for part in eid[:id_count]),
                *_cells(storage.edge_properties(eid), edge_rest),
            ]
            for eid in storage.edges()
        ),
    )


def load_storage(
    path: Path | str,
    format: GraphFormat | str | None = None,
    *,
    schema: JoernSchema | None = None,
) -> Storage:
    """Read any graph file format into a new storage.

    Args:
        path: The graph file or folder.
        format: Its graph file format, a GraphFormat or its value, or
            None to detect it.
        schema: The Joern schema of the reader; None takes the bundled
            schema. JSON and the phpjoern CSV pair do not use it.

    Returns:
        The storage.

    Raises:
        FormatError: If the format is not detected or the file breaks
            its layout.
        ValueError: If format names no GraphFormat; or if a JSON file
            is not JSON, lacks "nodes" or "edges", names one edge
            identifier twice, or an "incoming" pair names an edge the
            file lacks.
        KeyError: If an edge object of a JSON file lacks "from", "to"
            or "type", or an "incoming" pair names an unknown node.
        OSError: If the path cannot be read.
    """
    path = Path(path)
    fmt = detect_format(path) if format is None else GraphFormat(format)
    if fmt is GraphFormat.JSON:
        return _read_json(path)
    if fmt is GraphFormat.PHPJOERN_CSV:
        return _read_phpjoern_csv(path / "nodes.csv", path / "rels.csv")
    base = read_graph(path, fmt, schema_or_bundled(schema))
    return Storage(base)


def save_flatgraph(
    storage: Storage, path: Path | str, *, schema: JoernSchema | None = None
) -> dict[str, str]:
    """Write a storage to a flatgraph file that Joern 4 loads.

    Args:
        storage: Graph to write; left unchanged.
        path: Flatgraph file, replaced if present.
        schema: The Joern schema to check and write against; None takes
            the bundled schema.

    Returns:
        The map from each node identifier that changed to its new
        identifier.

    Raises:
        SchemaError: If the storage fails the schema check; nothing is
            written.
        OSError: If the file cannot be written.
    """
    resolved = schema_or_bundled(schema)
    resolved.check(storage)
    return FlatgraphWriter(storage, resolved).write(Path(path))
