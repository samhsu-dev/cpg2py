from __future__ import annotations

import abc
from typing import Any

from .._exceptions import NodeNotFoundError
from .storage import Storage


# B024: subclasses need not override any method, so none is abstract.
class NodeQuerier(abc.ABC):  # noqa: B024
    """Base class for node property access, queries, and updates.

    Attributes:
        node_id: Identifier of the node; the constructor checks that the
            storage contains it.
        properties: Property dictionary of the node.
    """

    def __init__(self, graph: Storage, nid: str) -> None:
        """Initialize node querier and validates node existence.

        Args:
            graph: Storage instance containing the graph.
            nid: Node identifier.

        Raises:
            NodeNotFoundError: If node does not exist in the graph.
        """
        self.__nid: str = str(nid)
        self.__graph: Storage = graph
        if not graph.contains_node(self.__nid):
            raise NodeNotFoundError(str(nid))

    @property
    def node_id(self) -> str:
        """Return the node identifier."""
        return self.__nid

    @property
    def properties(self) -> dict[str, Any]:
        """Return a copy of the node property dictionary.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        return self.__graph.node_properties(self.__nid)

    def get_property(self, *prop_names: str) -> Any | None:
        """Return the first non-None value of the given property names.

        Args:
            prop_names: Property name alternatives to try.

        Returns:
            First found value, or None if none found.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        prop_values = (
            self.__graph.node_property(self.__nid, p_name) for p_name in prop_names
        )
        return next((value for value in prop_values if value is not None), None)

    def set_property(self, key: str, value: Any) -> None:
        """Set single node property value.

        Args:
            key: Property key.
            value: Property value.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        self.__graph.set_node_property(self.__nid, key, value)

    def set_properties(self, props: dict[str, Any]) -> None:
        """Update multiple node properties at once.

        Args:
            props: Dictionary of property key-value pairs.

        Raises:
            NodeNotFoundError: If the node was removed.
        """
        self.__graph.set_node_properties(self.__nid, props)
