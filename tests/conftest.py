"""Fixtures that the tests of every directory share."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest

from cpg2py import CpgGraph, load_cpg_graph
from cpg2py._abc import Storage
from cpg2py._abc.base import GraphBuilder


@pytest.fixture
def storage() -> Storage:
    return Storage()


@pytest.fixture
def storage_with_single_edge(storage: Storage) -> Storage:
    """Storage with the nodes 1 and 2 and the edge (1, 2, T)."""
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge("1", "2", "T")
    return storage


@pytest.fixture
def based_storage() -> Storage:
    """Base nodes 1, 2, 3; edges (1,2,A,0), (1,2,A,1), (2,3,B,0)."""
    builder = GraphBuilder()
    builder.add_node("1", {"name": "a"})
    builder.add_node("2", {"name": "b"})
    builder.add_node("3", {})
    builder.add_edge("1", "2", "A", {"w": 1})
    builder.add_edge("1", "2", "A", {"w": 2})
    builder.add_edge("2", "3", "B", {})
    return Storage(builder.freeze())


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """Directory of the hand-written inputs, one per behaviour."""
    return Path(__file__).parent / "data"


@pytest.fixture(scope="session")
def tiny_fg(data_dir: Path) -> Path:
    """Flatgraph file of tests/data/tiny-src by Joern 4.0.655."""
    return data_dir / "tiny-fg.bin"


@pytest.fixture
def node_ids() -> Callable[[Iterable[Any]], list[str]]:
    """Return a function that lists the identifier of each node."""

    def ids(nodes: Iterable[Any]) -> list[str]:
        return [n.node_id for n in nodes]

    return ids


@pytest.fixture
def case_dir() -> Callable[..., Path]:
    """Return a function that gives the data directory of a behaviour
    or of one of its cases."""

    def case(data_dir: Path, behaviour: str, case: str | None = None) -> Path:
        base = data_dir / behaviour
        return base if case is None else base / case

    return case


@pytest.fixture
def load_csv_pair() -> Callable[[Path], CpgGraph]:
    """Return a function that loads nodes.csv and edges.csv of a
    directory with load_cpg_graph."""

    def load(directory: Path) -> CpgGraph:
        return load_cpg_graph(directory / "nodes.csv", directory / "edges.csv")

    return load


@pytest.fixture
def expected_json() -> Callable[[Path], Any]:
    """Return a function that reads expected.json of a directory."""

    def expected(directory: Path) -> Any:
        return json.loads((directory / "expected.json").read_text(encoding="utf-8"))

    return expected


@pytest.fixture
def storage_copy() -> Callable[[Storage], tuple[dict[str, Any], dict[Any, Any]]]:
    """Return a function that copies every node and edge of a storage
    with its properties; a later change of the storage leaves the copy
    as it is."""

    def copy_of(storage: Storage) -> tuple[dict[str, Any], dict[Any, Any]]:
        nodes = {nid: storage.node_properties(nid) for nid in storage.nodes()}
        edges = {eid: storage.edge_properties(eid) for eid in storage.edges()}
        return copy.deepcopy((nodes, edges))

    return copy_of


@pytest.fixture
def graph_snapshot() -> Callable[[Storage], dict[str, Any]]:
    """Return a function that lists the nodes and edges of a storage.

    Each edge carries its edge key. Nodes and edges are sorted by
    identifier, since the readers decide no order among them.
    """

    def snapshot(storage: Storage) -> dict[str, Any]:
        nodes = {nid: storage.node_properties(nid) for nid in sorted(storage.nodes())}
        edges = [
            {
                "from": eid[0],
                "to": eid[1],
                "type": eid[2],
                "key": eid[3],
                "props": storage.edge_properties(eid),
            }
            for eid in sorted(storage.edges())
        ]
        return {"nodes": nodes, "edges": edges}

    return snapshot
