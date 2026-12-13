"""Edge order in the incoming slices of a base layer.

The edges named by the supplied incoming orders come first, followed by
the others.
"""

from __future__ import annotations

from array import array
from collections import deque
from itertools import repeat

from ._recorded import Outgoing, Recorded

_NO_EDGE = -1  # stands for the edge index of a named edge not found yet


def incoming_order(recorded: Recorded, out: Outgoing) -> list[int]:
    """Return edge indices in incoming slice order.

    Named edges come first in call and source order, then the other
    edges in edge index order. When no edge key is recorded, the
    parallel edges of out take the edge keys 0, 1, ... in edge index
    order.

    Raises:
        ValueError: If the supplied incoming orders name more edges
            from a source of an edge type than the target has.
    """
    # Edge indices of each edge type, in edge index order.
    by_type: list[array[int]] = [array("q") for _ in recorded.types]
    appends = [group.append for group in by_type]
    for e, t in enumerate(out.typ):
        appends[t](e)
    matching = _Matching(recorded, out)
    # One edge type at a time, so the tables hold one edge type.
    for etype, group in zip(recorded.types, by_type, strict=True):
        matching.match(etype, group)
    return matching.order()


class _Matching:
    """A matcher for the named edges of one base layer.

    It matches each named edge with its edge index.
    """

    def __init__(self, recorded: Recorded, out: Outgoing) -> None:
        added_src = recorded.src
        self._recorded = recorded
        self._nodes = len(recorded.ids)
        self._out_src = array("q", map(added_src.__getitem__, out.old_of))
        self._out_dst = out.dst
        # The edge keys to fill, or None when edge keys are recorded.
        self._out_key = None if recorded.keys else out.key
        self._named = [0] * recorded.named_count
        self._rest: list[int] = []
        # Position, source and target of the first named edge with no
        # matching edge.
        self._missing = (recorded.named_count, 0, 0)

    def match(self, etype: str, group: array[int]) -> None:
        """Place the edges of one edge type.

        The argument group holds their edge indices in edge index order.
        """
        nodes, out_src, out_dst = self._nodes, self._out_src, self._out_dst
        # Source and target form the key source * nodes + target.
        keys = [out_src[e] * nodes + out_dst[e] for e in group]
        # Edges of one key share their source, so the counting sort
        # by source keeps their addition order.
        first = dict(zip(reversed(keys), reversed(group), strict=True))
        later: dict[int, deque[int]] = {}
        if len(first) < len(keys):
            later = self._parallel(keys, group, first)
        del keys
        named_edges = self._recorded.named_in.get(etype)
        if named_edges is not None:
            self._place(named_edges, first, later)
        self._rest.extend(first.values())
        for queue in later.values():
            self._rest.extend(queue)

    def _parallel(
        self, keys: list[int], group: array[int], first: dict[int, int]
    ) -> dict[int, deque[int]]:
        """Return the remaining parallel edges for each key.

        Exclude the first edge in edge index order for each key.
        """
        later: dict[int, deque[int]] = {}
        for key, e in zip(keys, group, strict=True):
            if first[key] != e:
                queue = later.get(key)
                if queue is None:
                    later[key] = queue = deque()
                queue.append(e)
        out_key = self._out_key
        if out_key is not None:
            for queue in later.values():
                for k, e in enumerate(queue, 1):
                    out_key[e] = k
        return later

    def _place(
        self,
        named_edges: tuple[array[int], array[int], array[int]],
        first: dict[int, int],
        later: dict[int, deque[int]],
    ) -> None:
        """Assign an edge index to each named edge of one edge type.

        The source node indices, target node indices and positions
        specify the edges. Take each index out of first or later.
        """
        nodes = self._nodes
        in_src, in_dst, in_pos = named_edges
        keys = [s * nodes + d for s, d in zip(in_src, in_dst, strict=True)]
        found = list(map(first.pop, keys, repeat(_NO_EDGE, len(keys))))
        if _NO_EDGE in found:
            for i, e in enumerate(found):
                if e >= 0:
                    continue
                queue = later.get(keys[i])
                if queue:
                    found[i] = queue.popleft()
                elif in_pos[i] < self._missing[0]:
                    self._missing = (in_pos[i], in_src[i], in_dst[i])
        named = self._named
        for pos, e in zip(in_pos, found, strict=True):
            named[pos] = e

    def order(self) -> list[int]:
        """Return the named edges, then the others by edge index.

        Raises:
            ValueError: If a named edge has no matching edge.
        """
        recorded, missing = self._recorded, self._missing
        types = set(recorded.types)
        for etype, (in_src, in_dst, in_pos) in recorded.named_in.items():
            if etype not in types and in_pos[0] < missing[0]:
                missing = (in_pos[0], in_src[0], in_dst[0])
        if missing[0] < recorded.named_count:
            ids = recorded.ids
            raise ValueError(
                f"add_in_edges names more edges from"
                f" '{ids[missing[1]]}' to"
                f" '{ids[missing[2]]}' of the named"
                " edge type than the base layer holds"
            )
        self._rest.sort()
        self._named.extend(self._rest)
        return self._named
