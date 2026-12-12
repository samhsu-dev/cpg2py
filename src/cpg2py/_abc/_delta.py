"""Property dictionaries of the delta layer of a storage."""

from __future__ import annotations

from typing import Any, Callable, Generic, TypeVar

_Id = TypeVar("_Id")


class DeltaProperties(Generic[_Id]):
    """Current properties of the nodes, or of the edges, of a storage.

    Attributes:
        added: Property dictionary of each added element, by its
            identifier.
        changed: Property dictionary of each base element that was
            written, by its node index or edge index.
    """

    def __init__(
        self,
        keys: list[tuple[str, ...]],
        cols: dict[str, dict[int, Any]],
        base_index: Callable[[_Id], int],
    ) -> None:
        """Initialize with no added and no changed element.

        Args:
            keys: Property keys of each base element, by its index.
            cols: Base values of each property key, by element index.
            base_index: Returns the index of a base element that is not
                removed, and raises the not-found error of the element
                otherwise.
        """
        self.added: dict[_Id, dict[str, Any]] = {}
        self.changed: dict[int, dict[str, Any]] = {}
        self.__keys = keys
        self.__cols = cols
        self.__base_index = base_index

    def __of_base(self, idx: int) -> dict[str, Any]:
        props = self.changed.get(idx)
        if props is not None:
            return props
        return {key: self.__cols[key][idx] for key in self.__keys[idx]}

    def current(self, element: _Id) -> dict[str, Any]:
        """Return the property dictionary of element; the caller does
        not change it."""
        props = self.added.get(element)
        if props is not None:
            return props
        return self.__of_base(self.__base_index(element))

    def writable(self, element: _Id) -> dict[str, Any]:
        """Return the dictionary of the delta layer that holds the
        properties of element, copying those of a base element once."""
        props = self.added.get(element)
        if props is not None:
            return props
        idx = self.__base_index(element)
        props = self.changed[idx] = self.__of_base(idx)
        return props

    def value(self, element: _Id, key: str) -> Any | None:
        """Return the property of element with property key key, or
        None when element lacks it."""
        props = self.added.get(element)
        if props is not None:
            return props.get(key)
        idx = self.__base_index(element)
        changed = self.changed.get(idx)
        if changed is not None:
            return changed.get(key)
        return self.__cols.get(key, {}).get(idx)
