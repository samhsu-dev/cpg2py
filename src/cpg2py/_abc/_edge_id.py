"""The edge identifier and the conversion of an argument to one."""

from __future__ import annotations

from typing import Any, Union

from ._edge_key import edge_key

EdgeId = tuple[str, str, str, int]
"""Edge identifier: (source, target, edge type, edge key)."""

# Evaluated at import, where Python before 3.10 has no `X | Y` of types.
EdgeArg = Union[EdgeId, tuple[str, str, str]]
"""Edge identifier argument: an EdgeId, or a 3-tuple naming edge key
0."""


def as_edge_id(edge_id: EdgeArg | tuple[Any, ...]) -> EdgeId:
    """Convert an edge identifier; a 3-tuple names edge key 0.

    Raises:
        ValueError: If edge_id is not a tuple of three or four items,
            or the edge key check refuses its edge key.
    """
    if isinstance(edge_id, tuple):
        if len(edge_id) == 4:
            source, target, edge_type, key = edge_id
            # An identifier a storage returned is used as it is.
            if type(key) is not int or key < 0:
                key = edge_key(key)
            elif type(source) is type(target) is type(edge_type) is str:
                return edge_id
            return (str(source), str(target), str(edge_type), key)
        if len(edge_id) == 3:
            return (str(edge_id[0]), str(edge_id[1]), str(edge_id[2]), 0)
    raise ValueError("an edge identifier is a tuple of three or four items")
