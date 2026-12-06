"""Fixtures that the tests of every directory share."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import pytest

from cpg2py._abc import Storage


@pytest.fixture
def storage() -> Storage:
    return Storage()


@pytest.fixture
def storage_with_single_edge(storage: Storage) -> Storage:
    """Storage with the nodes 1 and 2 and the edge (1, 2, T)."""
    storage.add_node("1")
    storage.add_node("2")
    storage.add_edge(("1", "2", "T"))
    return storage


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """Directory of the hand-written inputs, one per behaviour."""
    return Path(__file__).parent / "data"


@pytest.fixture
def graph_snapshot() -> Callable[[Storage], dict[str, Any]]:
    """Return a function that lists the nodes and edges of a storage."""

    def snapshot(target: Storage) -> dict[str, Any]:
        nodes = {
            nid: dict(target.get_node_props(nid) or {})
            for nid in sorted(target.get_nodes())
        }
        edges = [
            {
                "from": eid[0],
                "to": eid[1],
                "type": eid[2],
                "props": dict(target.get_edge_props(eid) or {}),
            }
            for eid in sorted(target.get_edges())
        ]
        return {"nodes": nodes, "edges": edges}

    return snapshot
