from __future__ import annotations

import abc
from typing import Any

from .._exceptions import EdgeNotFoundError
from .storage import Storage


# B024: subclasses need not override any method, so none is abstract.
class AbcEdgeQuerier(abc.ABC):  # noqa: B024
    """Base class for edge property access, queries, and updates.

    Attributes:
        edge_id: Identifier (from_nid, to_nid, edge_type) of the edge;
            the constructor checks that the storage contains it.
        from_nid: Source node identifier.
        to_nid: Target node identifier.
        edge_type: Edge type string.
        properties: Property dictionary of the edge, or None if absent.
    """

    def __init__(self, graph: Storage, f_nid: str, t_nid: str, e_type: str) -> None:
        """Initialize edge querier and validates edge existence.

        Args:
            graph: Storage instance containing the graph.
            f_nid: Source node ID.
            t_nid: Target node ID.
            e_type: Edge type string.

        Raises:
            EdgeNotFoundError: If edge does not exist in the graph.
        """
        self.__graph: Storage = graph
        self.__edge_id: tuple[str, str, str] = (str(f_nid), str(t_nid), str(e_type))
        if not graph.contains_edge(self.__edge_id):
            raise EdgeNotFoundError(f_nid, t_nid, e_type)

    @property
    def edge_id(self) -> tuple[str, str, str]:
        """Return the edge identifier (from_nid, to_nid, edge_type)."""
        return self.__edge_id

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
    def properties(self) -> dict[str, Any] | None:
        """Return the edge property dictionary, or None if absent."""
        return self.__graph.get_edge_props(self.__edge_id)

    def get_property(self, *prop_names: str) -> Any | None:
        """Return the first non-None value of the given property names.

        Args:
            prop_names: Property name alternatives to try.

        Returns:
            First found value, or None if none found.
        """
        prop_values = (
            self.__graph.get_edge_prop(self.__edge_id, p_name) for p_name in prop_names
        )
        return next((value for value in prop_values if value is not None), None)

    def set_property(self, key: str, value: Any) -> bool:
        """Set single edge property value.

        Args:
            key: Property key.
            value: Property value.

        Returns:
            True if property was set, False if edge does not exist.
        """
        return self.__graph.set_edge_prop(self.__edge_id, key, value)

    def set_properties(self, props: dict[str, Any]) -> bool:
        """Update multiple edge properties at once.

        Args:
            props: Dictionary of property key-value pairs.

        Returns:
            True if the properties were updated, False if the edge
            does not exist.
        """
        return self.__graph.set_edge_props(self.__edge_id, props)
