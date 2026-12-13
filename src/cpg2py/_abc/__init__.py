"""Storage and querier base classes.

The base classes cover node, edge and graph queriers.
"""

from __future__ import annotations

__all__ = ["Storage", "GraphQuerier", "NodeQuerier", "EdgeQuerier"]

from .edge import EdgeQuerier
from .graph import GraphQuerier
from .node import NodeQuerier
from .storage import Storage
