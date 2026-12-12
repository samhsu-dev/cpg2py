"""Base class of the node queriers."""

from __future__ import annotations

import abc
from typing import Any

from .._exceptions import NodeNotFoundError
from ._values import first_not_none
from .storage import Storage


# B024: subclasses need not override any method, so none is abstract.
class NodeQuerier(abc.ABC):  # noqa: B024
    """Base class for node property access, queries, and updates.

    Attributes:
        node_id: Identifier of the node; the constructor checks that the
            storage contains it.
        properties: Property dictionary of the node.
    """

    def __init__(self, storage: Storage, node_id: str) -> None:
        """Initialize the node querier and check that the node exists.

        Args:
            storage: Storage that holds the node.
            node_id: Node identifier.

        Raises:
            NodeNotFoundError: If the storage holds no such node.
        """
        self.__node_id: str = str(node_id)
        self.__storage: Storage = storage
        if not storage.contains_node(self.__node_id):
            raise NodeNotFoundError(self.__node_id)

    @property
    def node_id(self) -> str:
        """Return the node identifier."""
        return self.__node_id

    def _reads(self, storage: Storage) -> bool:
        """Tell whether this querier was created over storage, compared
        by identity."""
        return self.__storage is storage

    @property
    def properties(self) -> dict[str, Any]:
        """Return a new dictionary of the node properties; its values
        are the objects the storage holds.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        return self.__storage.node_properties(self.__node_id)

    def get_property(self, name: str) -> Any | None:
        """Return the value of one property.

        Args:
            name: Property key.

        Returns:
            The value, or None when the node lacks the key.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        return self.__storage.node_property(self.__node_id, name)

    def first_property(self, *names: str) -> Any | None:
        """Return the first non-None value of the given property keys.

        Args:
            names: Property keys to try in order.

        Returns:
            First value that is not None, or None when no key gives one.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        return first_not_none(self.get_property, names)

    def set_property(self, name: str, value: Any) -> None:
        """Set single node property value.

        Args:
            name: Property key.
            value: Property value.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        self.__storage.set_node_property(self.__node_id, name, value)

    def set_properties(self, properties: dict[str, Any]) -> None:
        """Update multiple node properties at once.

        Args:
            properties: Dictionary of property key-value pairs.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        self.__storage.set_node_properties(self.__node_id, properties)
