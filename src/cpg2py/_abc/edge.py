"""Base class of the edge queriers."""

from __future__ import annotations

import abc
from typing import Any

from .._exceptions import EdgeNotFoundError
from . import _edge_key
from ._values import first_not_none
from .storage import EdgeId, Storage


# B024: subclasses need not override any method, so none is abstract.
class EdgeQuerier(abc.ABC):  # noqa: B024
    """Base class for edge property access, queries, and updates.

    Attributes:
        edge_id: Edge identifier (source, target, edge type, edge key);
            the constructor checks that the storage holds it.
        source_id: Source node identifier.
        target_id: Target node identifier.
        edge_type: Edge type string.
        edge_key: Edge key that tells parallel edges of one source,
            target and edge type apart.
        properties: Property dictionary of the edge.
    """

    def __init__(
        self, storage: Storage, source: str, target: str, edge_type: str, key: int = 0
    ) -> None:
        """Initialize the edge querier and check that the edge exists.

        Args:
            storage: Storage that holds the edge.
            source: Source node identifier.
            target: Target node identifier.
            edge_type: Edge type string.
            key: Edge key.

        Raises:
            ValueError: If the edge key check refuses key.
            EdgeNotFoundError: If the storage holds no such edge.
        """
        self.__storage: Storage = storage
        if type(key) is not int or key < 0:
            key = _edge_key.edge_key(key)
        self.__edge_id: EdgeId = (str(source), str(target), str(edge_type), key)
        if not storage.contains_edge(self.__edge_id):
            raise EdgeNotFoundError(*self.__edge_id)

    @property
    def edge_id(self) -> EdgeId:
        """Return the edge identifier.

        The identifier is (source, target, edge type, edge key).
        """
        return self.__edge_id

    @property
    def edge_key(self) -> int:
        """Return the edge key."""
        return self.__edge_id[3]

    @property
    def source_id(self) -> str:
        """Return the source node identifier."""
        return self.__edge_id[0]

    @property
    def target_id(self) -> str:
        """Return the target node identifier."""
        return self.__edge_id[1]

    @property
    def edge_type(self) -> str:
        """Return the edge type string."""
        return self.__edge_id[2]

    @property
    def properties(self) -> dict[str, Any]:
        """Return a new dictionary of the edge properties; its values
        are the objects the storage holds.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        return self.__storage.edge_properties(self.__edge_id)

    def get_property(self, name: str) -> Any | None:
        """Return the value of one property.

        Args:
            name: Property key.

        Returns:
            The value, or None when the edge lacks the key.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        return self.__storage.edge_property(self.__edge_id, name)

    def first_property(self, *names: str) -> Any | None:
        """Return the first non-None value of the given property keys.

        Args:
            names: Property keys to try in order.

        Returns:
            First value that is not None, or None when no key gives one.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        return first_not_none(self.get_property, names)

    def set_property(self, name: str, value: Any) -> None:
        """Set single edge property value.

        Args:
            name: Property key.
            value: Property value.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        self.__storage.set_edge_property(self.__edge_id, name, value)

    def set_properties(self, properties: dict[str, Any]) -> None:
        """Update multiple edge properties at once.

        Args:
            properties: Dictionary of property key-value pairs.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        self.__storage.set_edge_properties(self.__edge_id, properties)
