from __future__ import annotations

import abc
from typing import Any

from .._exceptions import EdgeNotFoundError
from .storage import EdgeId, Storage


# B024: subclasses need not override any method, so none is abstract.
class EdgeQuerier(abc.ABC):  # noqa: B024
    """Base class for edge property access, queries, and updates.

    Attributes:
        edge_id: Identifier (from_nid, to_nid, edge_type, edge_key) of
            the edge; the constructor checks that the storage holds it.
        from_nid: Source node identifier.
        to_nid: Target node identifier.
        edge_type: Edge type string.
        edge_key: Edge key that tells parallel edges of one source,
            target and edge type apart.
        properties: Property dictionary of the edge.
    """

    def __init__(
        self, graph: Storage, f_nid: str, t_nid: str, e_type: str, key: int = 0
    ) -> None:
        """Initialize edge querier and validates edge existence.

        Args:
            graph: Storage instance containing the graph.
            f_nid: Source node ID.
            t_nid: Target node ID.
            e_type: Edge type string.
            key: Edge key.

        Raises:
            EdgeNotFoundError: If edge does not exist in the graph.
        """
        self.__graph: Storage = graph
        self.__edge_id: EdgeId = (str(f_nid), str(t_nid), str(e_type), int(key))
        if not graph.contains_edge(self.__edge_id):
            raise EdgeNotFoundError(*self.__edge_id[:3], key=self.__edge_id[3])

    @property
    def edge_id(self) -> EdgeId:
        """Return the edge identifier.

        The identifier is (from_nid, to_nid, edge_type, edge_key).
        """
        return self.__edge_id

    @property
    def edge_key(self) -> int:
        """Return the edge key."""
        return self.__edge_id[3]

    @property
    def from_nid(self) -> str:
        """Return the source node identifier."""
        return self.__edge_id[0]

    @property
    def to_nid(self) -> str:
        """Return the target node identifier."""
        return self.__edge_id[1]

    @property
    def edge_type(self) -> str:
        """Return the edge type string."""
        return self.__edge_id[2]

    @property
    def properties(self) -> dict[str, Any]:
        """Return a copy of the edge property dictionary.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        return self.__graph.edge_properties(self.__edge_id)

    def get_property(self, *prop_names: str) -> Any | None:
        """Return the first non-None value of the given property names.

        Args:
            prop_names: Property name alternatives to try.

        Returns:
            First found value, or None if none found.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        prop_values = (
            self.__graph.edge_property(self.__edge_id, p_name) for p_name in prop_names
        )
        return next((value for value in prop_values if value is not None), None)

    def set_property(self, key: str, value: Any) -> None:
        """Set single edge property value.

        Args:
            key: Property key.
            value: Property value.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        self.__graph.set_edge_property(self.__edge_id, key, value)

    def set_properties(self, props: dict[str, Any]) -> None:
        """Update multiple edge properties at once.

        Args:
            props: Dictionary of property key-value pairs.

        Raises:
            EdgeNotFoundError: If the edge was removed.
        """
        self.__graph.set_edge_properties(self.__edge_id, props)
