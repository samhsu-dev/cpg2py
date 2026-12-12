"""Property dictionaries of the delta layer of a storage."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

_Id = TypeVar("_Id")


class DeltaProperties(Generic[_Id]):
    """Current properties of the nodes, or of the edges, of a storage.

    Attributes:
        added: Property dictionary of each added element, by its
            identifier.
        changed: Property dictionary of each base element that was
            written, by its node index or edge index.
        removed: Node index or edge index of each removed base element.
    """

    def __init__(
        self,
        keys: list[tuple[str, ...]],
        cols: dict[str, dict[int, Any]],
        base_index: Callable[[_Id], int | None],
        not_found: Callable[[_Id], Exception],
    ) -> None:
        """Initialize with no added, changed or removed element.

        Args:
            keys: Property keys of each base element, by its index.
            cols: Base values of each property key, by element index.
            base_index: Returns the index of a base element, and None
                for an identifier that names no base element.
            not_found: Returns the error to raise for an element that
                is neither added nor a base element that is not removed.
        """
        self.added: dict[_Id, dict[str, Any]] = {}
        self.changed: dict[int, dict[str, Any]] = {}
        self.removed: set[int] = set()
        self.__keys = keys
        self.__cols = cols
        self.__base_index = base_index
        self.__not_found = not_found

    def current(self, element: _Id) -> dict[str, Any]:
        """Return the property dictionary of element; the caller does
        not change it."""
        props = self.added.get(element)
        if props is not None:
            return props
        idx = self.__base_index(element)
        if idx is None or idx in self.removed:
            raise self.__not_found(element)
        props = self.changed.get(idx)
        if props is not None:
            return props
        cols = self.__cols
        return {key: cols[key][idx] for key in self.__keys[idx]}

    def writable(self, element: _Id) -> dict[str, Any]:
        """Return the dictionary of the delta layer that holds the
        properties of element, copying those of a base element once."""
        props = self.added.get(element)
        if props is not None:
            return props
        idx = self.__base_index(element)
        if idx is None or idx in self.removed:
            raise self.__not_found(element)
        props = self.changed.get(idx)
        if props is None:
            props = self.changed[idx] = self.current(element)
        return props

    def value(self, element: _Id, key: str) -> Any | None:
        """Return the property of element with property key key, or
        None when element lacks it."""
        props = self.added.get(element)
        if props is not None:
            return props.get(key)
        idx = self.__base_index(element)
        if idx is None or idx in self.removed:
            raise self.__not_found(element)
        changed = self.changed.get(idx)
        if changed is not None:
            return changed.get(key)
        col = self.__cols.get(key)
        return None if col is None else col.get(idx)
