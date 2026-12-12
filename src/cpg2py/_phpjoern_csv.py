"""Reader and writer of the phpjoern CSV pair of a storage."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from csv import DictReader, writer
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc.storage import EdgeId
from ._logger import get_logger

logger = get_logger()

_NODE_ID_COLUMN = "id:int"
_EDGE_ID_COLUMNS = ("start", "end", "type")
_KEY_COLUMN = "key:int"


def _edge_column(row: Mapping[str, str | None], name: str) -> str:
    # The cell of an edge CSV row under the header name ("start", "end"
    # or "type"), else under "<name>:str", converted with str(); "None"
    # when the row has neither.
    value = row.get(name)
    if value is None:
        value = row.get(f"{name}:str")
    return str(value)


def read_storage(nodes: Path | str, edges: Path | str) -> Storage:
    # Reads a phpjoern CSV pair into a new storage. Logs one warning for
    # each node row whose node exists, each source or target no node
    # row named, and each edge row whose edge exists.
    storage = Storage()
    with open(nodes, encoding="utf-8", newline="") as node_file:
        for node_props in DictReader(node_file, delimiter="\t"):
            _add_node_row(storage, node_props)
    with open(edges, encoding="utf-8", newline="") as edge_file:
        for edge_props in DictReader(edge_file, delimiter="\t"):
            _add_edge_row(storage, edge_props)
    return storage


def _add_node_row(storage: Storage, row: dict[str, Any]) -> None:
    """Add the node of one node row; a row without identifier adds
    none."""
    nid = row.get(_NODE_ID_COLUMN)
    if nid is None:
        nid = row.get("id")
    if nid is None:
        return
    if not storage.add_node(nid):
        logger.warning("Node %s already exists in the graph", nid)
    storage.set_node_properties(nid, row)


def _add_edge_row(storage: Storage, row: dict[str, Any]) -> None:
    """Add the edge of one edge row and each node it lacks."""
    source = _edge_column(row, "start")
    target = _edge_column(row, "end")
    key_cell = row.pop(_KEY_COLUMN, None)
    edge_id = (
        source,
        target,
        _edge_column(row, "type"),
        int(key_cell) if key_cell else 0,
    )
    for node_id in (source, target):
        if storage.add_node(node_id):
            logger.warning("Node %s does not exist", node_id)
    if storage.contains_edge(edge_id):
        logger.warning("Edge %s -> %s already exists in the graph", source, target)
    edge_id = storage.add_edge(*edge_id)
    storage.set_edge_properties(edge_id, row)


def _cell(value: Any) -> str:
    # The CSV cell text of a property value; TypeError for a value that
    # is not JSON-serializable.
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


def _check_values(props: Mapping[str, Any], ids: Mapping[str, str], owner: str) -> None:
    # ValueError for an identifier property that differs from its part
    # of the identifier; TypeError for a value that is not
    # JSON-serializable.
    for key, value in props.items():
        text = _cell(value)
        if key in ids and value is not None and text != ids[key]:
            raise ValueError(f"{owner} property '{key}' is '{text}', not '{ids[key]}'")


def _edge_id_texts(eid: EdgeId) -> dict[str, str]:
    """Return the identifier column texts of an edge."""
    return {"start": eid[0], "end": eid[1], "type": eid[2], _KEY_COLUMN: str(eid[3])}


def _write_rows(path: Path | str, header: list[str], rows: Iterable[list[str]]) -> None:
    """Write a header row and rows as one tab-separated UTF-8 file."""
    with open(path, "w", encoding="utf-8", newline="") as file:
        out = writer(file, delimiter="\t", lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def _checked_node_columns(storage: Storage) -> list[str]:
    # Checks every node property value and returns the property keys
    # other than the identifier column, in first-seen order.
    cols: dict[str, None] = {}
    for nid in storage.nodes():
        props = storage.node_properties(nid)
        _check_values(props, {_NODE_ID_COLUMN: nid}, f"node '{nid}'")
        cols.update(dict.fromkeys(props))
    cols.pop(_NODE_ID_COLUMN, None)
    return list(cols)


def _checked_edge_columns(storage: Storage) -> tuple[list[str], bool]:
    # Checks every edge property value and returns the property keys
    # other than the identifier columns, in first-seen order, and
    # whether the edge file needs the edge key column.
    cols: dict[str, None] = {}
    keyed = False
    for eid in storage.edges():
        props = storage.edge_properties(eid)
        _check_values(props, _edge_id_texts(eid), f"edge {eid}")
        cols.update(dict.fromkeys(props))
        keyed = keyed or eid[3] != 0
    keyed = keyed or _KEY_COLUMN in cols
    for name in (*_EDGE_ID_COLUMNS, _KEY_COLUMN):
        cols.pop(name, None)
    return list(cols), keyed


def write_storage(storage: Storage, nodes: Path | str, edges: Path | str) -> None:
    # Writes a storage as a phpjoern CSV pair; its errors are those of
    # the save_tsv docstring.
    #
    # Both checks run before a file is opened, so that an error leaves
    # both files unopened.
    node_rest = _checked_node_columns(storage)
    edge_rest, keyed = _checked_edge_columns(storage)
    _write_rows(
        nodes,
        [_NODE_ID_COLUMN, *node_rest],
        (
            [nid, *_cells(storage.node_properties(nid), node_rest)]
            for nid in storage.nodes()
        ),
    )
    id_cols = [*_EDGE_ID_COLUMNS, *((_KEY_COLUMN,) if keyed else ())]
    _write_rows(
        edges,
        [*id_cols, *edge_rest],
        (
            [
                *(str(part) for part in eid[: len(id_cols)]),
                *_cells(storage.edge_properties(eid), edge_rest),
            ]
            for eid in storage.edges()
        ),
    )
