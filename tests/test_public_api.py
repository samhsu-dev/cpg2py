"""Tests of the public names of the package (cpg2py).

test_public_names_are_exported:
    Every name the documentation tells callers to import from cpg2py is
    in __all__ and importable from the package.
"""

from __future__ import annotations

import cpg2py

PUBLIC_NAMES = {
    "load_cpg_graph",
    "save_tsv",
    "load_storage",
    "save_json",
    "save_flatgraph",
    "load_joern_graph",
    "CpgGraph",
    "CpgNode",
    "CpgEdge",
    "JoernGraph",
    "JoernNode",
    "JoernEdge",
    "GraphQuerier",
    "NodeQuerier",
    "EdgeQuerier",
    "Storage",
    "GraphFormat",
    "JoernSchema",
    "PropertySpec",
    "PropertyType",
    "PropertyQuantity",
    "CpgError",
    "NodeNotFoundError",
    "EdgeNotFoundError",
    "TopFileNotFoundError",
    "FormatError",
    "SchemaError",
    "get_logger",
    "set_log_level",
}


def test_public_names_are_exported() -> None:
    assert set(cpg2py.__all__) == PUBLIC_NAMES
    for name in PUBLIC_NAMES:
        assert getattr(cpg2py, name) is not None
