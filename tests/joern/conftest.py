"""Fixtures of the Joern querier tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from cpg2py import JoernGraph, load_joern_graph


@pytest.fixture(scope="session")
def tiny_fg(data_dir: Path) -> Path:
    """Flatgraph file of tests/data/tiny-src by Joern 4.0.655."""
    return data_dir / "tiny-fg.bin"


@pytest.fixture
def tiny(tiny_fg: Path) -> JoernGraph:
    """JoernGraph over a new storage read from tiny-fg.bin."""
    return load_joern_graph(tiny_fg)
