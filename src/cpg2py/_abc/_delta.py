"""Property dictionaries of the delta layer of a storage."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

_Id = TypeVar("_Id")


@dataclass(frozen=True, eq=False)
class BaseProperties:
    """Properties of the nodes, or of the edges, of a base layer.

    Attributes:
        keys: Property keys of each base element, by its index.
        cols: Base values of each property key, by element index.
    """

    keys: list[tuple[str, ...]]
    cols: dict[str, dict[int, Any]]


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
        base: BaseProperties,
        base_index: Callable[[_Id], int | None],
        not_found: Callable[[_Id], Exception],
    ) -> None:
        """Initialize with no added, changed or removed element.

        Args:
            base: Properties of the base elements.
            base_index: Returns the index of a base element, and None
                for an identifier that names no base element.
            not_found: Returns the error to raise for an element that
                is neither added nor a base element that is not removed.
        """
        self.added: dict[_Id, dict[str, Any]] = {}
        self.changed: dict[int, dict[str, Any]] = {}
        self.removed: set[int] = set()
        self._keys = base.keys
        self._cols = base.cols
        self._base_index = base_index
        self._not_found = not_found

    # The three readers below repeat the check of the base index: a
    # shared method adds one call to every property read, which the
    # timings of reading node properties show.

    def current(self, element: _Id) -> dict[str, Any]:
        """Return the property dictionary of element.

        The caller must leave the dictionary unchanged.
        """
        props = self.added.get(element)
        if props is not None:
            return props
        idx = self._base_index(element)
        if idx is None or idx in self.removed:
            raise self._not_found(element)
        props = self.changed.get(idx)
        if props is not None:
            return props
        cols = self._cols
        return {key: cols[key][idx] for key in self._keys[idx]}

    def writable(self, element: _Id) -> dict[str, Any]:
        """Return the properties of element in the delta layer.

        Copy the properties of a base element into the dictionary only
        once.
        """
        props = self.added.get(element)
        if props is not None:
            return props
        idx = self._base_index(element)
        if idx is None or idx in self.removed:
            raise self._not_found(element)
        props = self.changed.get(idx)
        if props is None:
            props = self.changed[idx] = self.current(element)
        return props

    def value(self, element: _Id, key: str) -> Any | None:
        """Return the property of element with property key key.

        Return None if element lacks the property.
        """
        props = self.added.get(element)
        if props is not None:
            return props.get(key)
        idx = self._base_index(element)
        if idx is None or idx in self.removed:
            raise self._not_found(element)
        changed = self.changed.get(idx)
        if changed is not None:
            return changed.get(key)
        col = self._cols.get(key)
        return None if col is None else col.get(idx)
