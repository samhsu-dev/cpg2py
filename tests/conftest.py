"""Fixtures that the tests of every directory share."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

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
