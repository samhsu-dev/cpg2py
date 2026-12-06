"""Load a Storage from JSON or a CpgGraph from tab-separated CSV."""

from __future__ import annotations

from collections.abc import Mapping
from csv import DictReader
from pathlib import Path

from ._abc import Storage
from ._cpg import CpgGraph
from ._logger import get_logger

# The package name gives this module the logger "cpg2py.cpg2py".
logger = get_logger(__package__)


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
    with open(node_csv, encoding="utf-8") as n_file:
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
    with open(edge_csv, encoding="utf-8") as f:
        reader = DictReader(f, delimiter="\t")
        for edge_props in reader:
            f_nid = _edge_column(edge_props, "start")
            t_nid = _edge_column(edge_props, "end")
            e_type = _edge_column(edge_props, "type")
            edge_id = (f_nid, t_nid, e_type)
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
