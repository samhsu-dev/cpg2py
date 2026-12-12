# Extending

> Builds a graph querier for another graph schema by subclassing `GraphQuerier`, `NodeQuerier` and `EdgeQuerier`.

## Quick Start

```python
from __future__ import annotations

from cpg2py import EdgeQuerier, GraphQuerier, NodeQuerier, Storage


class MyNode(NodeQuerier):
    @property
    def name(self) -> str | None:
        return self.first_property("name", "name:str")


class MyEdge(EdgeQuerier):
    pass


class MyGraph(GraphQuerier[MyNode, MyEdge]):
    def node(self, node_id: str) -> MyNode:
        return MyNode(self.storage, node_id)

    def edge(self, source: str, target: str, edge_type: str, key: int = 0) -> MyEdge:
        return MyEdge(self.storage, source, target, edge_type, key)


storage = Storage()
for node_id in ("1", "2", "3"):
    storage.add_node(node_id)
storage.add_edge("1", "2", "CALLS")
storage.add_edge("2", "3", "CALLS")
graph = MyGraph(storage)
```

## API

Constructors:

- **`GraphQuerier(storage: Storage)`** — Wraps a storage.
- **`NodeQuerier(storage: Storage, node_id: str)`** — Views one node. Raises `NodeNotFoundError` when it is absent.
- **`EdgeQuerier(storage: Storage, source: str, target: str, edge_type: str, key: int = 0)`** — Views one edge. Raises `EdgeNotFoundError` when it is absent.

Abstract methods of `GraphQuerier` (implement both):

- **`node(node_id: str) -> _GenericNode`** — Returns the node querier for an identifier. Raises `NodeNotFoundError` when the node is absent.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> _GenericEdge`** — Returns the edge querier for an edge identifier; `key` is the edge key that tells parallel edges apart. Raises `EdgeNotFoundError` when the edge is absent.

Inherited methods of `GraphQuerier`: `storage`, `nodes`, `first_node`, `edges`, `successors`, `predecessors`, `descendants`, `ancestors`; signatures as on [CPG graph](cpg-graph.md).

Inherited members of `NodeQuerier`: `node_id`, `properties`, `get_property(name)`, `first_property(*names)`, `set_property(name, value)`, `set_properties(properties)`. `EdgeQuerier` adds `edge_id`, `source_id`, `target_id`, `edge_type`, `edge_key`.

```python
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
print([n.node_id for n in graph.descendants(graph.node("1"), max_depth=1)])  # ['2']
```

## Configuration

| Parameter | Values |
|-----------|--------|
| `max_depth` of `descendants` and `ancestors` | `None`: no limit; `k ≥ 0`: nodes at distance 1 to `k`; negative: `ValueError` |

## Gotchas

- `node` and `edge` overrides return a querier or raise `NodeNotFoundError` / `EdgeNotFoundError`; they never return `None`.
- The inherited methods pass the node identifier, and all four parts of an edge identifier, by position.
- An exception raised by `node` or `edge` propagates out of `nodes`, `edges`, `successors`, `predecessors`, `descendants` and `ancestors`.
- `get_property(name)` reads one property key; `first_property(*names)` returns the first value that is not `None`, so list schema variants such as `"lineno:int", "lineno"` in priority order.
- `NodeQuerier` and `EdgeQuerier` declare no abstract methods; subclass them only to add accessors.
