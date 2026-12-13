"""Joern node property type and property quantity.

Property values are checked against both.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import Any

from .._abc.storage import Storage
from .._decimal import shown


class PropertyType(str, enum.Enum):
    """The value type of a Joern node property."""

    INT = "int"
    STRING = "string"
    BOOL = "bool"
    REF = "ref"


class PropertyQuantity(str, enum.Enum):
    """How many values a Joern node property holds."""

    ONE = "one"
    OPTION = "option"
    MULTI = "multi"


@dataclass(frozen=True)
class PropertySpec:
    """The type and quantity of one property of one node label."""

    type: PropertyType
    quantity: PropertyQuantity


_INT_MIN, _INT_MAX = -(2**31), 2**31 - 1


def _type_ok(storage: Storage, ptype: PropertyType, value: Any) -> bool:
    if ptype is PropertyType.INT:
        return (
            isinstance(value, int)
            and not isinstance(value, bool)
            and _INT_MIN <= value <= _INT_MAX
        )
    if ptype is PropertyType.BOOL:
        return isinstance(value, bool)
    if ptype is PropertyType.STRING:
        return isinstance(value, str)
    return isinstance(value, str) and storage.contains_node(value)


def value_problem(storage: Storage, spec: PropertySpec, value: Any) -> str | None:
    """Return why value breaks spec, or None.

    A value of type REF must name a node of storage.
    """
    expected = spec.type.value
    if spec.type is PropertyType.REF:
        expected = "node identifier of the storage"
    elif spec.type is PropertyType.INT:
        expected = "int of 32 bits"
    if spec.quantity is PropertyQuantity.MULTI:
        if not isinstance(value, list):
            return f"must be a list of {expected}, got {shown(value)}"
        for item in value:
            if not _type_ok(storage, spec.type, item):
                return f"must hold {expected} values, got {shown(item)}"
        return None
    if not _type_ok(storage, spec.type, value):
        return f"must be {expected}, got {shown(value)}"
    return None
