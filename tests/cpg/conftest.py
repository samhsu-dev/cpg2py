"""Fixtures of the tests of the cpg package."""

from __future__ import annotations

import pytest

from cpg2py._abc import Storage
from cpg2py._cpg import CpgGraph


@pytest.fixture
def graph(storage: Storage) -> CpgGraph:
    """CpgGraph over the empty storage fixture."""
    return CpgGraph(storage)
