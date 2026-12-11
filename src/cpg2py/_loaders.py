"""Load a Storage from any graph file format, from JSON or a CpgGraph
from tab-separated CSV.

Also writes a Storage back as the tab-separated CSV pair or as a
flatgraph file.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from csv import DictReader, writer
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc.storage import EdgeId
from ._cpg import CpgGraph
from ._formats import GraphFormat, JoernSchema, detect_format, read_graph
from ._formats.flatgraph import FlatgraphWriter
from ._logger import get_logger

# The package name gives this module the logger "cpg2py.cpg2py".
logger = get_logger(__package__)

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


def storage_from_json(path: Path | str) -> Storage:
    """Create a Storage instance populated from a JSON file.

    Args:
        path: Path to JSON file (Path or str).

    Returns:
        New Storage instance containing the graph.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If the JSON lacks the "nodes" or "edges" key.
        KeyError: If an edge object is missing "from", "to", or "type".
    """
    storage = Storage()
    storage.load_json(path)
    return storage


def cpg_graph(node_csv: Path, edge_csv: Path, verbose: bool = False) -> CpgGraph:
    """Create a CPG graph from CSV files.

    Args:
        node_csv: Path to the nodes CSV file
        edge_csv: Path to the edges CSV file
        verbose: If True, log warnings for duplicate nodes/edges

    Returns:
        Graph instance loaded from CSV files
    """
    storage = Storage()
    with open(node_csv, encoding="utf-8", newline="") as n_file:
        reader = DictReader(n_file, delimiter="\t")
        for node_props in reader:
            nid = node_props.get("id:int", None)
            if nid is None:
                nid = node_props.get("id")
            if nid is None:
                continue
            if not storage.add_node(nid) and verbose:
                logger.warning("Node %s already exists in the graph", nid)
            if not storage.set_node_props(nid, node_props) and verbose:
                logger.warning("Failed to set properties for node %s", nid)
    with open(edge_csv, encoding="utf-8", newline="") as f:
        reader = DictReader(f, delimiter="\t")
        for edge_props in reader:
            f_nid = _edge_column(edge_props, "start")
            t_nid = _edge_column(edge_props, "end")
            e_type = _edge_column(edge_props, "type")
            key_cell = edge_props.pop(_KEY_COLUMN, None)
            edge_id = (f_nid, t_nid, e_type, int(key_cell) if key_cell else 0)
            if not storage.contains_node(edge_id[0]):
                storage.add_node(edge_id[0])
                if verbose:
                    logger.warning("Node %s does not exist", edge_id[0])
            if not storage.contains_node(edge_id[1]):
                storage.add_node(edge_id[1])
                if verbose:
                    logger.warning("Node %s does not exist", edge_id[1])
            if not storage.add_edge(edge_id) and verbose:
                logger.warning(
                    "Edge %s -> %s already exists in the graph", f_nid, t_nid
                )
            if not storage.set_edge_props(edge_id, edge_props) and verbose:
                logger.warning("Failed to set properties for edge %s", edge_id)
    return CpgGraph(storage)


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


def save_tsv(storage: Storage, node_csv: Path | str, edge_csv: Path | str) -> None:
    """Write a storage as the tab-separated node and edge files.

    cpg_graph reads the two files back with the same nodes, edges and
    edge keys; property values come back as text.

    Args:
        storage: Graph to write; left unchanged.
        node_csv: Node file, replaced if present.
        edge_csv: Edge file, replaced if present.

    Raises:
        ValueError: If an identifier property differs from its part.
        TypeError: If a property value is not JSON-serializable.
        OSError: If a file cannot be written.
    """
    # Pass 1 checks every value and collects the headers, so that an
    # error leaves both files unopened.
    node_cols: dict[str, None] = {}
    for nid in storage.get_nodes():
        props = storage.get_node_props(nid) or {}
        _check_ids(props, {_NODE_ID_COLUMN: nid}, f"node '{nid}'")
        node_cols.update(dict.fromkeys(props))
    node_cols.pop(_NODE_ID_COLUMN, None)

    edge_cols: dict[str, None] = {}
    keyed = False
    for eid in storage.get_edges():
        props = storage.get_edge_props(eid) or {}
        _check_ids(props, _edge_ids(eid), f"edge {eid}")
        edge_cols.update(dict.fromkeys(props))
        keyed = keyed or eid[3] != 0
    keyed = keyed or _KEY_COLUMN in edge_cols
    for name in (*_EDGE_ID_COLUMNS, _KEY_COLUMN):
        edge_cols.pop(name, None)

    node_rest = list(node_cols)
    _write_rows(
        node_csv,
        [_NODE_ID_COLUMN, *node_rest],
        (
            [nid, *(_cell(props.get(k)) for k in node_rest)]
            for nid in storage.get_nodes()
            for props in (storage.get_node_props(nid) or {},)
        ),
    )
    edge_rest = list(edge_cols)
    id_count = 4 if keyed else 3
    _write_rows(
        edge_csv,
        [*_EDGE_ID_COLUMNS, *((_KEY_COLUMN,) if keyed else ()), *edge_rest],
        (
            [
                *(str(part) for part in eid[:id_count]),
                *(_cell(props.get(k)) for k in edge_rest),
            ]
            for eid in storage.get_edges()
            for props in (storage.get_edge_props(eid) or {},)
        ),
    )


def storage_from_file(
    path: Path | str,
    format: GraphFormat | str | None = None,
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
        ValueError: If format names no GraphFormat, or as
            storage_from_json raises it.
        KeyError: As storage_from_json raises it.
        OSError: If the path cannot be read.
    """
    path = Path(path)
    fmt = detect_format(path) if format is None else GraphFormat(format)
    if fmt is GraphFormat.JSON:
        return storage_from_json(path)
    if fmt is GraphFormat.PHPJOERN_CSV:
        return cpg_graph(path / "nodes.csv", path / "rels.csv").storage
    base = read_graph(path, fmt, schema or JoernSchema.bundled())
    return Storage(base)


def save_flatgraph(
    storage: Storage, path: Path | str, schema: JoernSchema | None = None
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
    schema = schema or JoernSchema.bundled()
    schema.check(storage)
    return FlatgraphWriter(storage, schema).write(Path(path))
