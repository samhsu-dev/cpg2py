# Extending

> Builds a graph querier for another graph schema by subclassing `GraphQuerier`, `NodeQuerier` and `EdgeQuerier`.

## Quick Start

```python
from cpg2py import EdgeQuerier, GraphQuerier, NodeQuerier, Storage


class MyNode(NodeQuerier): ...


class MyEdge(EdgeQuerier): ...


class MyGraph(GraphQuerier[MyNode, MyEdge]):
    def node(self, node_id: str) -> MyNode:
        return MyNode(self.storage, node_id)

    def edge(self, source: str, target: str, edge_type: str, key: int = 0) -> MyEdge:
        return MyEdge(self.storage, source, target, edge_type, key)


graph = MyGraph(Storage())
```

## API

Constructors:

- **`GraphQuerier(storage: Storage)`** — Wraps a storage.
- **`NodeQuerier(storage: Storage, node_id: str)`** — Views one node. Raises `NodeNotFoundError` when it is absent.
- **`EdgeQuerier(storage: Storage, source: str, target: str, edge_type: str, key: int = 0)`** — Views one edge. Raises `EdgeNotFoundError` when it is absent.

Abstract methods of `GraphQuerier` (implement both):

- **`node(node_id: str) -> _GenericNode`** — Returns the node querier for an identifier. Raises `NodeNotFoundError` when the node is absent.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> _GenericEdge`** — Returns the edge querier for an edge identifier; `key` is the edge key that tells parallel edges apart. Raises `EdgeNotFoundError` when the edge is absent and `ValueError` when `key` is not an edge key.

Inherited members of `GraphQuerier` (`NodeCondition` is `Callable[[_GenericNode], bool]`, `EdgeCondition` is `Callable[[_GenericEdge], bool]`):

- **`storage -> Storage`** — The storage given at construction.
- **`nodes(where: NodeCondition = ...) -> Iterable[_GenericNode]`** — Yields every node the condition accepts.
- **`first_node(where: NodeCondition = ...) -> _GenericNode | None`** — Returns the first node the condition accepts, or `None`.
- **`edges(where: EdgeCondition = ...) -> Iterable[_GenericEdge]`** — Yields every edge the condition accepts.
- **`successors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`** — Yields the target of each outgoing edge the condition accepts.
- **`predecessors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`** — Yields the source of each incoming edge the condition accepts.
- **`descendants(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`** — Yields every node reachable over outgoing edges the condition accepts, nearest first, excluding `node`. Raises `ValueError` when `max_depth` is neither `None` nor an `int` of at least 0; a `bool` and a `float` are refused.
- **`ancestors(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`** — Yields the same over incoming edges. Raises `ValueError` when `max_depth` is neither `None` nor an `int` of at least 0; a `bool` and a `float` are refused.

Members of `NodeQuerier` (each but `node_id` raises `NodeNotFoundError` once the node is removed; `first_property()` with no name returns `None` instead):

- **`node_id -> str`** — The node identifier.
- **`properties -> dict[str, Any]`** — A new dictionary of the properties; its values are the objects the storage holds, not copies.
- **`get_property(name: str) -> Any | None`** — Returns one property value; `None` when the key is absent.
- **`first_property(*names: str) -> Any | None`** — Returns the first value among the property keys that is not `None`, else `None`.
- **`set_property(name: str, value: Any) -> None`** — Sets one property.
- **`set_properties(properties: dict[str, Any]) -> None`** — Merges properties.

Members of `EdgeQuerier`: the five members of `NodeQuerier` after `node_id`, each raising `EdgeNotFoundError` once the edge is removed where its `NodeQuerier` member raises `NodeNotFoundError`, and:

- **`edge_id -> EdgeId`** — The edge identifier `(source, target, edge type, edge key)`.
- **`source_id -> str`** — The node identifier of the source.
- **`target_id -> str`** — The node identifier of the target.
- **`edge_type -> str`** — The edge type.
- **`edge_key -> int`** — The edge key.

```python
class NamedNode(NodeQuerier):
    @property
    def name(self) -> str:
        return self.first_property("name", "name:str") or ""
```

```python
for node_id in ("1", "2", "3"):
    graph.storage.add_node(node_id)
graph.storage.add_edge("1", "2", "CONNECTS")
graph.storage.add_edge("2", "3", "CONNECTS")
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
print([n.node_id for n in graph.descendants(graph.node("1"), max_depth=1)])  # ['2']
```

## Configuration

| Parameter | Values |
|-----------|--------|
| `max_depth` of `descendants` and `ancestors` | `None`: no limit; an `int` `k ≥ 0`: nodes at distance 1 to `k`; a negative `int`, a `bool`, a `float` or any other value: `ValueError` |

## Gotchas

- `successors`, `predecessors`, `descendants` and `ancestors` raise `ValueError` at the call, before iteration, for a node querier from a different `Storage` object.
- A traversal method checks its node argument once at the call and reads edges directly from the storage, so overriding one traversal method does not change another.
- `node` and `edge` overrides return a querier or raise `NodeNotFoundError` / `EdgeNotFoundError`; they never return `None`.
- Every name of these classes that starts with one underscore belongs to the class, state and methods alike; a subclass must not assign or define one. `GraphQuerier`: the attribute `_storage` and the methods `_check_storage`, `_successors` and `_predecessors`. `NodeQuerier`: the attributes `_storage` and `_node_id` and the method `_reads`. `EdgeQuerier`: the attributes `_storage` and `_edge_id`. `CpgNode` adds the method `_integer` and `JoernGraph` the attribute `_schema`; `CpgGraph`, `CpgEdge`, `JoernNode` and `JoernEdge` add none. The names of `Storage` are listed in [storage.md](storage.md), Gotchas.
- `copy.deepcopy` and a pickle round trip of a graph querier give a graph querier of the same type over a copy of its storage; a `JoernGraph` copy holds a copy of its Joern schema. A change of the copy leaves the original as it is.
- The inherited methods pass the node identifier, and all four parts of an edge identifier, by position.
- An exception raised by `node`, by `edge` or by a condition passed as `where` propagates unchanged out of `nodes`, `first_node`, `edges`, `successors`, `predecessors`, `descendants` and `ancestors`, at the iteration step that met it.
- Adding or removing a node or an edge while a generator of `successors`, `predecessors`, `descendants` or `ancestors` is not exhausted leaves its further items undefined, and a later step may raise; collect it with `list()` before changing the storage. `nodes` and `edges` raise `RuntimeError` at the next item instead.
- `get_property(name)` reads one property key; `first_property(*names)` returns the first value that is not `None`, so list schema variants such as `"lineno:int", "lineno"` in priority order.
- `NodeQuerier` and `EdgeQuerier` declare no abstract methods; subclass them only to add accessors.
