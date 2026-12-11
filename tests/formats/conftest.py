"""Fixtures of the graph file format tests."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

import pytest

from cpg2py._formats.schema import JoernSchema


@pytest.fixture(scope="session")
def tiny_fg(data_dir: Path) -> Path:
    """Flatgraph file of tests/data/tiny-src by Joern 4.0.655."""
    return data_dir / "tiny-fg.bin"


@pytest.fixture(scope="session")
def tiny_exp(data_dir: Path) -> Path:
    """Exports of tiny-fg.bin by joern-export, one folder per format."""
    return data_dir / "tiny-exp"


@pytest.fixture(scope="session")
def schema() -> JoernSchema:
    return JoernSchema.bundled()


@pytest.fixture(scope="session")
def tiny_manifest(tiny_fg: Path) -> dict[str, Any]:
    """The JSON manifest at the end of tiny-fg.bin."""
    raw = tiny_fg.read_bytes()
    (offset,) = struct.unpack_from("<q", raw, 8)
    manifest: dict[str, Any] = json.loads(raw[offset:])
    return manifest
