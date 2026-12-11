# Extending

> Builds a graph querier for another graph schema by subclassing `AbcGraphQuerier`, `AbcNodeQuerier` and `AbcEdgeQuerier`.

## Quick Start

```python
from __future__ import annotations

from cpg2py import AbcEdgeQuerier, AbcGraphQuerier, AbcNodeQuerier, Storage


class MyNode(AbcNodeQuerier):
    @property
    def name(self) -> str | None:
        return self.get_property("name", "name:str")


class MyEdge(AbcEdgeQuerier):
    pass


class MyGraph(AbcGraphQuerier[MyNode, MyEdge]):
    def node(self, whose_id_is: str) -> MyNode:
        return MyNode(self.storage, whose_id_is)

    def edge(self, fid: str, tid: str, eid: str, key: int = 0) -> MyEdge:
        return MyEdge(self.storage, fid, tid, eid, key)


storage = Storage()
for nid in ("1", "2", "3"):
    storage.add_node(nid)
storage.add_edge(("1", "2", "CALLS"))
storage.add_edge(("2", "3", "CALLS"))
graph = MyGraph(storage)
```

## API

Constructors:

- **`AbcGraphQuerier(target: Storage, maxdepth: int = -1)`** — Wraps a storage; `maxdepth` limits `descendants` and `ancestors`.
- **`AbcNodeQuerier(graph: Storage, nid: str)`** — Views one node. Raises `NodeNotFoundError` when it is absent.
- **`AbcEdgeQuerier(graph: Storage, f_nid: str, t_nid: str, e_type: str, key: int = 0)`** — Views one edge. Raises `EdgeNotFoundError` when it is absent.

Abstract methods of `AbcGraphQuerier` (implement both):

- **`node(whose_id_is: str) -> _GenericNode | None`** — Returns the node querier for an identifier.
- **`edge(fid: str, tid: str, eid: str, key: int = 0) -> _GenericEdge | None`** — Returns the edge querier for an edge identifier; `key` is the edge key that tells parallel edges apart.

Inherited methods of `AbcGraphQuerier`: `storage`, `nodes`, `first_node`, `edges`, `succ`, `prev`, `descendants`, `ancestors`; signatures as on [CPG graph](cpg-graph.md).

Inherited members of `AbcNodeQuerier`: `node_id`, `properties`, `get_property(*names)`, `set_property(key, value)`, `set_properties(props)`. `AbcEdgeQuerier` adds `edge_id`, `from_nid`, `to_nid`, `edge_type`, `edge_key`.

```python
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
shallow = MyGraph(storage, maxdepth=2)
print([n.node_id for n in shallow.descendants(shallow.node("1"))])  # ['2']
```

## Configuration

| Parameter | Values |
|-----------|--------|
| `maxdepth` | `-1`: no limit; `k ≥ 1`: nodes at distance 1 to `k − 1`; `0`: nothing |

## Gotchas

- Name the first parameter of a `node` override `whose_id_is`; the inherited methods pass it by keyword and raise `TypeError` otherwise.
- An `edge` override takes the edge key as its fourth parameter; the inherited methods pass all four parts by position.
- `nodes`, `edges`, `succ` and `prev` skip a `None` returned by `node` or `edge`; an exception raised by them propagates.
- `get_property(*names)` returns the first value that is not `None`; list schema variants such as `"lineno:int", "lineno"` in priority order.
- `AbcNodeQuerier` and `AbcEdgeQuerier` declare no abstract methods; subclass them only to add accessors.
