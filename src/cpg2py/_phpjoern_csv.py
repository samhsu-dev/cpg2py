"""Reader and writer of the phpjoern CSV pair of a storage."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from csv import DictReader, writer
from csv import Error as CsvError
from functools import partial
from pathlib import Path
from typing import Any

from ._abc import Storage
from ._abc._edge_key import edge_key
from ._abc.storage import EdgeId
from ._csv_cells import LongCells
from ._exceptions import FormatError
from ._json_values import Serializing
from ._logger import get_logger

logger = get_logger()

# Column names of the phpjoern CSV pair (model.md): the node
# identifier, the parts of an edge identifier and the edge key.
_NODE_ID_COLUMN = "id:int"
_EDGE_ID_COLUMNS = ("start", "end", "type")
_KEY_COLUMN = "key:int"
# The two forms of each column a header row must name.
_NODE_COLUMNS = ((_NODE_ID_COLUMN, "id"),)
_EDGE_COLUMNS = tuple((name, f"{name}:str") for name in _EDGE_ID_COLUMNS)


def _edge_column(row: Mapping[str, str], name: str) -> str:
    # The cell under name, else under "<name>:str"; the header row
    # names one of the two.
    value = row.get(name)
    return row[f"{name}:str"] if value is None else value


def _last_column(
    path: str, header: Sequence[str] | None, required: Iterable[tuple[str, str]]
) -> str:
    """Return the last column of the header row.

    The row must name one column of each required pair.

    Raises:
        FormatError: If the file has no header row, or the header row
            names neither column of a pair.
    """
    if not header:
        raise FormatError(path, "no header row")
    for first, second in required:
        if first not in header and second not in header:
            message = f"the header row names neither {first!r} nor {second!r}"
            raise FormatError(path, message)
    return header[-1]


def _read_rows(
    path: Path | str,
    required: Iterable[tuple[str, str]],
    add: Callable[[dict[str, Any]], None],
) -> None:
    """Call add with each row of a tab-separated file.

    Raises:
        FormatError: If the file breaks the layout, or add raises
            ValueError for a row; names the file and the line.
        OSError: If the file cannot be read.
    """
    with LongCells(), open(path, encoding="utf-8", newline="") as file:
        reader = DictReader(file, delimiter="\t")
        try:
            last = _last_column(str(path), reader.fieldnames, required)
            for row in reader:
                if None in row or row[last] is None:
                    raise ValueError("another number of cells than the header row")
                add(row)
        except FormatError:
            raise
        except UnicodeDecodeError as error:
            raise FormatError(str(path), f"not UTF-8 text: {error}") from error
        except (ValueError, CsvError) as error:
            where = f"line {reader.line_num}"
            raise FormatError(str(path), f"{where}: {error}") from error


def read_storage(nodes: Path | str, edges: Path | str) -> Storage:
    """Read a phpjoern CSV pair into a new storage.

    Raises:
        FormatError: If a file breaks the layout of its kind; names
            the file and the line.
        OSError: If a file cannot be read.
    """
    storage = Storage()
    repeated = _Cases("rows that repeat a node identifier")
    _read_rows(nodes, _NODE_COLUMNS, partial(_add_node_row, storage, repeated))
    _warn(nodes, (repeated,))
    counts = (
        _Cases("rows that repeat an edge"),
        _Cases("nodes created for a source or target without a node row"),
    )
    _read_rows(edges, _EDGE_COLUMNS, partial(_add_edge_row, storage, counts))
    _warn(edges, counts)
    return storage


class _Cases:
    """Number of the cases of one kind in a file, and the first one."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.count = 0
        self.first: object = None

    def add(self, case: object) -> None:
        """Count one case."""
        if not self.count:
            self.first = case
        self.count += 1


def _warn(path: Path | str, kinds: Iterable[_Cases]) -> None:
    """Log one warning for a file, when a kind counted a case."""
    parts = [f"{k.kind}: {k.count} (first: {k.first!r})" for k in kinds if k.count]
    if parts:
        logger.warning("%s: %s", path, "; ".join(parts))


def _node_id(value: str, role: str = "node identifier") -> str:
    if not value:
        raise ValueError(f"empty {role}")
    return value


def _add_node_row(storage: Storage, repeated: _Cases, row: dict[str, Any]) -> None:
    """Add the node of one node row."""
    nid = _node_id(row[_NODE_ID_COLUMN] if _NODE_ID_COLUMN in row else row["id"])
    if not storage.add_node(nid):
        repeated.add(nid)
    storage.set_node_properties(nid, row)


def _add_edge_row(
    storage: Storage, counts: tuple[_Cases, _Cases], row: dict[str, Any]
) -> None:
    """Add the edge of one edge row and each missing node.

    The tuple counts holds the repeated edges, then the created nodes.
    """
    source = _node_id(_edge_column(row, "start"), "source")
    target = _node_id(_edge_column(row, "end"), "target")
    key_cell = row.pop(_KEY_COLUMN, None)
    key = edge_key(key_cell) if key_cell else 0
    edge_id = (source, target, _edge_column(row, "type"), key)
    for node_id in (source, target):
        if storage.add_node(node_id):
            counts[1].add(node_id)
    if storage.contains_edge(edge_id):
        counts[0].add(edge_id)
    edge_id = storage.add_edge(*edge_id)
    storage.set_edge_properties(edge_id, row)


def _cell(value: Any) -> str:
    # TypeError of json.dumps for a value that is not JSON-serializable.
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):  # bool is an int
        return str(value)
    with Serializing():
        return json.dumps(value)


def _cells(props: Mapping[str, Any], names: list[str]) -> list[str]:
    """Return the cell text of the property under each name."""
    return [_cell(props.get(name)) for name in names]


def _check_values(props: Mapping[str, Any], ids: Mapping[str, str], owner: str) -> None:
    # _cell raises TypeError for a value that is not JSON-serializable.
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
    # The property keys besides the identifier, in first-seen order.
    cols: dict[str, None] = {}
    for nid in storage.nodes():
        props = storage.node_properties(nid)
        _check_values(props, {_NODE_ID_COLUMN: _node_id(nid)}, f"node '{nid}'")
        cols.update(dict.fromkeys(props))
    cols.pop(_NODE_ID_COLUMN, None)
    return list(cols)


def _checked_edge_columns(storage: Storage) -> tuple[list[str], bool]:
    # The same for edges, and whether to write the edge key column.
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
    """Write a storage as a phpjoern CSV pair that read_storage reads.

    Raises:
        ValueError: If a node identifier is empty or an identifier
            property differs from its part.
        TypeError: If a property value is not JSON-serializable.
        OSError: If a file cannot be written.
    """
    # Both checks run before any open, so an error opens no file.
    node_rest = _checked_node_columns(storage)
    edge_rest, keyed = _checked_edge_columns(storage)
    node_rows = (
        [nid, *_cells(storage.node_properties(nid), node_rest)]
        for nid in storage.nodes()
    )
    _write_rows(nodes, [_NODE_ID_COLUMN, *node_rest], node_rows)
    id_cols = [*_EDGE_ID_COLUMNS, *((_KEY_COLUMN,) if keyed else ())]
    edge_rows = _edge_rows(storage, len(id_cols), edge_rest)
    _write_rows(edges, [*id_cols, *edge_rest], edge_rows)


def _edge_rows(storage: Storage, parts: int, rest: list[str]) -> Iterator[list[str]]:
    """Return an iterator over the rows of the edges.

    Each row starts with the first parts items of the edge identifier,
    followed by the cells of rest.
    """
    return (
        [
            *(str(part) for part in eid[:parts]),
            *_cells(storage.edge_properties(eid), rest),
        ]
        for eid in storage.edges()
    )
