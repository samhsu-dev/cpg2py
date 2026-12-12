# Querier Design

The generic [graph querier](glossary-graph.md#graph-querier), [node querier](glossary-graph.md#node-querier) and [edge querier](glossary-graph.md#edge-querier) base classes. Concepts: [concept.md](concept.md); rules they obey: [model.md](model.md); the storage they read: [design-storage.md](design-storage.md); the CPG subclasses: [design-cpg.md](design-cpg.md); the Joern subclasses: [design-joern.md](design-joern.md).

## Design Overview

- **Classes**: `GraphQuerier`, `NodeQuerier`, `EdgeQuerier`
- **Relationships**: each of the three holds one `Storage`; `GraphQuerier` creates instances of its node and edge type parameters; `CpgGraph` extends `GraphQuerier[CpgNode, CpgEdge]` and `JoernGraph` extends `GraphQuerier[JoernNode, JoernEdge]`; `CpgNode` and `JoernNode` extend `NodeQuerier`; `CpgEdge` and `JoernEdge` extend `EdgeQuerier`.
- **Abstract**: `GraphQuerier` (implemented by `CpgGraph` and `JoernGraph`); `NodeQuerier` (extended by `CpgNode` and `JoernNode`) and `EdgeQuerier` (extended by `CpgEdge` and `JoernEdge`) declare no abstract method, so a subclass with no additions is instantiable.
- **Exceptions**: `CpgError` extends `Exception`; `NodeNotFoundError` extends `CpgError`, raised by `NodeQuerier` and `Storage`; `EdgeNotFoundError` extends `CpgError`, raised by `EdgeQuerier` and `Storage`.
- **Dependency roles**: Orchestrator: `GraphQuerier`. Data views: `NodeQuerier`, `EdgeQuerier`.

## Class / Type Specifications

### GraphQuerier[_GenericNode, _GenericEdge]

- **Responsibility**: retrieves, filters and traverses nodes and edges of one storage, typed by its node querier type `_GenericNode` (bound `NodeQuerier`) and edge querier type `_GenericEdge` (bound `EdgeQuerier`).
- **State**: the storage, in the attribute `_storage`. Every name of `GraphQuerier`, `NodeQuerier` and `EdgeQuerier` that starts with one underscore belongs to the class, state and methods alike, and a subclass must not assign or define it; for `GraphQuerier` these names are the attribute `_storage` and the methods `_check_storage`, `_successors` and `_predecessors`.
- **Copies**: `copy.deepcopy` and a pickle round trip of a graph querier, `CpgGraph` and `JoernGraph` included, give a graph querier of the same type over a copy of its storage ([design-storage.md](design-storage.md), Copies); a `JoernGraph` copy holds a copy of its Joern schema.
- **Class attributes**: `NodeCondition = Callable[[_GenericNode], bool]` and `EdgeCondition = Callable[[_GenericEdge], bool]`, the types of a [node condition](glossary-graph.md#node-condition) and an [edge condition](glossary-graph.md#edge-condition). Every `where` parameter defaults to a predicate that accepts everything.
- **Absent elements**: `node` and `edge` return a querier or raise; they never return `None`. An exception from `node` or `edge` propagates out of every method that calls them.
- **Laziness**: `nodes`, `edges`, `successors`, `predecessors`, `descendants` and `ancestors` return generators; they read the storage while the caller iterates.
- **Conditions**: a method calls its condition once per node querier or edge querier it reaches, in the order it yields, and only while the caller iterates. An exception a condition raises propagates unchanged out of the iteration step that called it, a `LookupError` or a `StopIteration` subclass included, except that Python turns a `StopIteration` leaving a generator into `RuntimeError`; the generator is finished after it.
- **Storage changes during an iteration**: `nodes` and `edges` raise the `RuntimeError` of `Storage.nodes` and `Storage.edges` at the next item after a node or an edge was added or removed. For `successors`, `predecessors`, `descendants`, `ancestors` and every method built on them, the result is undefined once a node or an edge is added or removed, by the caller or by a condition, while their generator is not exhausted: a later item may be missing or repeated, and a later step may raise. A caller that changes the storage collects the generator into a list first. A change of property values alone leaves every iteration defined.
- **Depth limit**: with `max_depth = None` the search of `descendants` and `ancestors` is unbounded; with `max_depth = k`, an `int` of at least 0, it yields the nodes at distance 1 to `k` from `node`, where the distance is the number of edges on the shortest accepted path. Any other `max_depth` raises `ValueError` at the call, before any iteration: a negative `int`, a `bool`, a `float` whatever its value, and a value of any other type.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(storage: Storage) -> None`**
  - **Behavior:** stores the storage.
  - **Input:** `storage`, the storage.
  - **Output:** none.
- **`storage -> Storage`** (property)
  - **Behavior:** returns the storage.
  - **Input:** none.
  - **Output:** the storage given at construction.
- **`node(node_id: str) -> _GenericNode`** (abstract)
  - **Behavior:** creates the node querier for a node identifier. The base methods pass the identifier by position.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the node querier.
  - **Errors:** `NodeNotFoundError` when the storage has no such node.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> _GenericEdge`** (abstract)
  - **Behavior:** creates the edge querier for an [edge identifier](glossary-graph.md#edge-identifier). The base methods pass all four components by position.
  - **Input:** `source`, `target`, the source and target node identifiers; `edge_type`, the edge type; `key`, the [edge key](glossary-graph.md#edge-key).
  - **Output:** the edge querier.
  - **Errors:** `EdgeNotFoundError` when the storage has no such edge; `ValueError` when the edge key check of [design-storage.md](design-storage.md) refuses `key`.
- **`nodes(where: NodeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** iterates the node identifiers of the storage, calls `node` on each and keeps the node queriers the condition accepts.
  - **Input:** `where`, the node condition.
  - **Output:** the accepted node queriers in [storage order](glossary-graph.md#storage-order).
- **`first_node(where: NodeCondition = ...) -> _GenericNode | None`**
  - **Behavior:** takes the first node `nodes` yields.
  - **Input:** `where`, the node condition.
  - **Output:** the node querier, or `None` when none is accepted.
- **`edges(where: EdgeCondition = ...) -> Iterable[_GenericEdge]`**
  - **Behavior:** iterates the edge identifiers of the storage, calls `edge` on each and keeps the edge queriers the condition accepts.
  - **Input:** `where`, the edge condition.
  - **Output:** the accepted edge queriers in storage order.
- **`successors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each outgoing edge of `node` whose edge querier the condition accepts, creates the node querier of its target.
  - **Input:** `node`, the node querier to start from; `where`, the edge condition.
  - **Output:** the target node queriers, one per accepted edge.
  - **Errors:** `ValueError` at the call when `node` is a node querier of another storage.
- **`predecessors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each incoming edge of `node` whose edge querier the condition accepts, creates the node querier of its source.
  - **Input:** `node`, the node querier to start from; `where`, the edge condition.
  - **Output:** the source node queriers, one per accepted edge.
  - **Errors:** `ValueError` at the call when `node` is a node querier of another storage.
- **`descendants(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`**
  - **Behavior:** breadth-first search over `successors` with `where`, limited by `max_depth` (Depth limit above).
  - **Input:** `node`, the node querier to start from; `where`, the edge condition; `max_depth`, the depth limit.
  - **Output:** each reachable node querier once, level by level, never `node` itself.
  - **Errors:** `ValueError` at the call when `node` is a node querier of another storage or `max_depth` is neither `None` nor an `int` of at least 0 that is no `bool`.
- **`ancestors(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`**
  - **Behavior:** the same search over `predecessors`.
  - **Input:** as in `descendants`.
  - **Output:** each reachable node querier once, level by level, never `node` itself.
  - **Errors:** `ValueError` at the call when `node` is a node querier of another storage or `max_depth` is neither `None` nor an `int` of at least 0 that is no `bool`.

### NodeQuerier

- **Responsibility**: reads and writes the properties of one node.
- **State**: the storage, in the attribute `_storage`; the node identifier, in the attribute `_node_id`. A subclass must not assign or define the names `NodeQuerier` keeps for itself: these two attributes and the method `_reads`.
- **Storage test**: `NodeQuerier._reads(storage: Storage) -> bool` compares storage objects by identity. Every graph querier method that takes a node querier uses `GraphQuerier._check_storage` at the call, before any iteration or depth check. A traversal method checks its node argument once at the call and reads edges directly from the storage, so overriding one traversal method does not change another. A different storage raises `ValueError` with the message `<parameter> '<node_id>' is a node querier of another storage`, even when both storages have equal contents. Two graph queriers over the same storage may use each other's node queriers.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(storage: Storage, node_id: str) -> None`**
  - **Behavior:** stores `str(node_id)` and the storage after checking that the storage holds the node.
  - **Input:** `storage`, the storage; `node_id`, the node identifier.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` when the storage has no such node.
- **`node_id -> str`** (property)
  - **Behavior:** returns the node identifier.
  - **Input:** none.
  - **Output:** the node identifier.
- **`properties -> dict[str, Any]`** (property)
  - **Behavior:** reads the property dictionary of the node from the storage.
  - **Input:** none.
  - **Output:** a new dictionary whose values are the objects the storage holds ([design-storage.md](design-storage.md) Property values).
  - **Errors:** `NodeNotFoundError` once the node is removed.
- **`get_property(name: str) -> Any | None`**
  - **Behavior:** reads one property of the node from the storage.
  - **Input:** `name`, the property key.
  - **Output:** the property value; `None` when the node lacks the key.
  - **Errors:** `NodeNotFoundError` once the node is removed.
- **`first_property(*names: str) -> Any | None`**
  - **Behavior:** reads the names in order with `get_property` and stops at the first value that is not `None`. Several names cover the spellings one property has across files, such as `lineno:int` and `lineno`.
  - **Input:** `names`, the property keys to try.
  - **Output:** the first value that is not `None`; `None` when no name gives one or no name is given.
  - **Errors:** `NodeNotFoundError` once the node is removed, when at least one name is given.
- **`set_property(name: str, value: Any) -> None`**
  - **Behavior:** sets one property.
  - **Input:** `name`, the property key; `value`, the property value.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` once the node is removed.
- **`set_properties(properties: dict[str, Any]) -> None`**
  - **Behavior:** merges `properties` into the properties of the node.
  - **Input:** `properties`, the properties to merge.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` once the node is removed.

### EdgeQuerier

- **Responsibility**: reads and writes the properties of one edge.
- **State**: the storage, in the attribute `_storage`; the edge identifier, in the attribute `_edge_id`. A subclass must not assign or define the names `EdgeQuerier` keeps for itself: these two attributes; it has no method whose name starts with one underscore.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(storage: Storage, source: str, target: str, edge_type: str, key: int = 0) -> None`**
  - **Behavior:** stores `(str(source), str(target), str(edge_type), edge key)` and the storage after checking that the storage holds the edge; the edge key is `key` taken through the edge key check of [design-storage.md](design-storage.md).
  - **Input:** `storage`, the storage; `source`, `target`, the source and target node identifiers; `edge_type`, the edge type; `key`, the edge key.
  - **Output:** none.
  - **Errors:** `ValueError` when the edge key check refuses `key`; `EdgeNotFoundError` when the storage has no such edge.
- **`edge_id -> EdgeId`**, **`source_id -> str`**, **`target_id -> str`**, **`edge_type -> str`**, **`edge_key -> int`** (properties)
  - **Behavior:** return the [edge identifier](glossary-graph.md#edge-identifier) and its four components.
  - **Input:** none.
  - **Output:** the edge identifier, the identifier of its source, the identifier of its target, its edge type and its edge key.
- **`properties`**, **`get_property`**, **`first_property`**, **`set_property`**, **`set_properties`**
  - **Behavior:** as in `NodeQuerier`, on the edge.
  - **Input:** as in `NodeQuerier`.
  - **Output:** as in `NodeQuerier`, with "edge" in place of "node".
  - **Errors:** `EdgeNotFoundError` once the edge is removed.

## Exception / Error Types

- **`CpgError(Exception)`** — base class of every cpg2py error. `copy.deepcopy` and a pickle round trip of a cpg2py error, `TopFileNotFoundError` ([design-cpg.md](design-cpg.md)), `FormatError` and `SchemaError` ([design-formats.md](design-formats.md)) included, give an error of the same type with the same message, the same `args` and equal attributes.
- **`NodeNotFoundError(node_id: str)`** — a node identifier names no node; attribute `node_id`; message `Node with id '<node_id>' not found in graph`.
- **`EdgeNotFoundError(source: str, target: str, edge_type: str, key: int = 0)`** — an edge identifier names no edge; attributes `source`, `target`, `edge_type`, `key`, the four components of that identifier; message `Edge from '<source>' to '<target>' with type '<edge_type>' and key <key> not found in graph`. A `key` of more decimal digits than `sys.get_int_max_str_digits()`, whose decimal text Python refuses to write, stands in the message as `<int too long to write>`, and every other `key` stands there as `format(key)` writes it, so an absent edge with such an edge key raises `EdgeNotFoundError` as any other absent edge does.

## Caller Examples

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
storage.add_edge("1", "2", "CONNECTS")
storage.add_edge("2", "3", "CONNECTS")
storage.set_node_property("3", "name:str", "leaf")
graph = MyGraph(storage)
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
print([n.node_id for n in graph.descendants(graph.node("1"), max_depth=1)])  # ['2']
print(graph.first_node(lambda n: n.name == "leaf").node_id)  # 3
```
