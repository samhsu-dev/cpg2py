# Querier Design

The generic [graph querier](glossary-graph.md#graph-querier), [node querier](glossary-graph.md#node-querier) and [edge querier](glossary-graph.md#edge-querier) base classes. Concepts: [concept.md](concept.md); rules they obey: [model.md](model.md); the storage they read: [design-storage.md](design-storage.md); the CPG subclasses: [design-cpg.md](design-cpg.md).

## Design Overview

- **Classes**: `GraphQuerier`, `NodeQuerier`, `EdgeQuerier`
- **Relationships**: each of the three holds one `Storage`; `GraphQuerier` creates instances of its node and edge type parameters; `CpgGraph` extends `GraphQuerier[CpgNode, CpgEdge]`, `CpgNode` extends `NodeQuerier`, `CpgEdge` extends `EdgeQuerier`.
- **Abstract**: `GraphQuerier` (implemented by `CpgGraph`); `NodeQuerier` (extended by `CpgNode`) and `EdgeQuerier` (extended by `CpgEdge`) declare no abstract method, so a subclass with no additions is instantiable.
- **Exceptions**: `CPGError` extends `Exception`; `NodeNotFoundError` extends `CPGError`, raised by `NodeQuerier` and `Storage`; `EdgeNotFoundError` extends `CPGError`, raised by `EdgeQuerier` and `Storage`.
- **Dependency roles**: Orchestrator: `GraphQuerier`. Data views: `NodeQuerier`, `EdgeQuerier`.

## Class Specifications

### GraphQuerier[_GenericNode, _GenericEdge]

- **Responsibility**: retrieves, filters and traverses nodes and edges of one storage, typed by its node querier type `_GenericNode` (bound `NodeQuerier`) and edge querier type `_GenericEdge` (bound `EdgeQuerier`).
- **State**: the storage.
- **Class attributes**: `NodeCondition = Callable[[_GenericNode], bool]` and `EdgeCondition = Callable[[_GenericEdge], bool]`, the types of a [node condition](glossary-graph.md#node-condition) and an [edge condition](glossary-graph.md#edge-condition). Every `where` parameter defaults to a predicate that accepts everything.
- **Absent elements**: `node` and `edge` return a querier or raise; they never return `None`. An exception from `node` or `edge` propagates out of every method that calls them.
- **Laziness**: `nodes`, `edges`, `successors`, `predecessors`, `descendants` and `ancestors` are generators; they read the storage while the caller iterates.
- **Depth limit**: with `max_depth = None` the search of `descendants` and `ancestors` is unbounded; with `max_depth = k ≥ 0` it yields the nodes at distance 1 to `k` from `node`, where the distance is the number of edges on the shortest accepted path; a negative `max_depth` raises `ValueError` at the call.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(target: Storage) -> None`**
  - **Behavior:** stores the storage.
  - **Input:** `target`, the storage.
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
  - **Errors:** `EdgeNotFoundError` when the storage has no such edge.
- **`nodes(where: NodeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** iterates the node identifiers of the storage, calls `node` on each and keeps the node queriers the condition accepts.
  - **Input:** `where`, the node condition.
  - **Output:** the accepted node queriers in storage insertion order.
- **`first_node(where: NodeCondition = ...) -> _GenericNode | None`**
  - **Behavior:** takes the first node `nodes` yields.
  - **Input:** `where`, the node condition.
  - **Output:** the node querier, or `None` when none is accepted.
- **`edges(where: EdgeCondition = ...) -> Iterable[_GenericEdge]`**
  - **Behavior:** iterates the edge identifiers of the storage, calls `edge` on each and keeps the edge queriers the condition accepts.
  - **Input:** `where`, the edge condition.
  - **Output:** the accepted edge queriers in storage insertion order.
- **`successors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each outgoing edge of `node` whose edge querier the condition accepts, creates the node querier of its target.
  - **Input:** `node`, the node querier to start from; `where`, the edge condition.
  - **Output:** the target node queriers, one per accepted edge.
- **`predecessors(node: _GenericNode, where: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each incoming edge of `node` whose edge querier the condition accepts, creates the node querier of its source.
  - **Input:** `node`, the node querier to start from; `where`, the edge condition.
  - **Output:** the source node queriers, one per accepted edge.
- **`descendants(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`**
  - **Behavior:** breadth-first search over `successors` with `where`, limited by `max_depth` (Depth limit above).
  - **Input:** `node`, the node querier to start from; `where`, the edge condition; `max_depth`, the depth limit.
  - **Output:** each reachable node querier once, level by level, never `node` itself.
  - **Errors:** `ValueError` when `max_depth` is negative.
- **`ancestors(node: _GenericNode, where: EdgeCondition = ..., max_depth: int | None = None) -> Iterable[_GenericNode]`**
  - **Behavior:** the same search over `predecessors`.
  - **Input:** as in `descendants`.
  - **Output:** each reachable node querier once, level by level, never `node` itself.
  - **Errors:** `ValueError` when `max_depth` is negative.

### NodeQuerier

- **Responsibility**: reads and writes the properties of one node.
- **State**: the storage; the node identifier.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(graph: Storage, nid: str) -> None`**
  - **Behavior:** stores `str(nid)` and the storage after checking that the storage holds the node.
  - **Input:** `graph`, the storage; `nid`, the node identifier.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` when the storage has no such node.
- **`node_id -> str`** (property)
  - **Behavior:** returns the node identifier.
  - **Input:** none.
  - **Output:** the node identifier.
- **`properties -> dict[str, Any]`** (property)
  - **Behavior:** reads the property dictionary of the node from the storage.
  - **Input:** none.
  - **Output:** a copy of the property dictionary.
  - **Errors:** `NodeNotFoundError` once the node is removed.
- **`get_property(*prop_names: str) -> Any | None`**
  - **Behavior:** tries the names in order. Several names cover schema variations such as `lineno:int` and `lineno`.
  - **Input:** `prop_names`, the property names to try.
  - **Output:** the first value that is not `None`; `None` when none matches.
  - **Errors:** `NodeNotFoundError` once the node is removed, when at least one name is given.
- **`set_property(key: str, value: Any) -> None`**
  - **Behavior:** sets one property.
  - **Input:** `key`, the property key; `value`, the property value.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` once the node is removed.
- **`set_properties(props: dict[str, Any]) -> None`**
  - **Behavior:** merges `props` into the properties.
  - **Input:** `props`, the properties to merge.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` once the node is removed.

### EdgeQuerier

- **Responsibility**: reads and writes the properties of one edge.
- **State**: the storage; the edge identifier.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(graph: Storage, f_nid: str, t_nid: str, e_type: str, key: int = 0) -> None`**
  - **Behavior:** stores `(str(f_nid), str(t_nid), str(e_type), int(key))` and the storage after checking that the storage holds the edge.
  - **Input:** `graph`, the storage; `f_nid`, `t_nid`, the source and target node identifiers; `e_type`, the edge type; `key`, the edge key.
  - **Output:** none.
  - **Errors:** `EdgeNotFoundError` when the storage has no such edge.
- **`edge_id -> EdgeId`**, **`from_nid -> str`**, **`to_nid -> str`**, **`edge_type -> str`**, **`edge_key -> int`** (properties)
  - **Behavior:** return the [edge identifier](glossary-graph.md#edge-identifier) and its four components.
  - **Input:** none.
  - **Output:** the edge identifier, its source, its target, its edge type and its edge key.
- **`properties`**, **`get_property`**, **`set_property`**, **`set_properties`**
  - **Behavior:** as in `NodeQuerier`, on the edge.
  - **Input:** as in `NodeQuerier`.
  - **Output:** as in `NodeQuerier`, with "edge" in place of "node".
  - **Errors:** `EdgeNotFoundError` once the edge is removed.

## Exception / Error Types

- **`CPGError(Exception)`** — base class of every cpg2py error.
- **`NodeNotFoundError(node_id: str, message: str | None = None)`** — a node identifier names no node; attribute `node_id`; default message `Node with id '<node_id>' not found in graph`.
- **`EdgeNotFoundError(from_id: str, to_id: str, edge_type: str, message: str | None = None, key: int = 0)`** — an edge identifier names no edge; attributes `from_id`, `to_id`, `edge_type`, `key`.

## Caller Examples

```python
from __future__ import annotations

from cpg2py import EdgeQuerier, GraphQuerier, NodeQuerier, Storage


class MyNode(NodeQuerier):
    @property
    def name(self) -> str | None:
        return self.get_property("name", "name:str")


class MyEdge(EdgeQuerier):
    pass


class MyGraph(GraphQuerier[MyNode, MyEdge]):
    def node(self, node_id: str) -> MyNode:
        return MyNode(self.storage, node_id)

    def edge(self, source: str, target: str, edge_type: str, key: int = 0) -> MyEdge:
        return MyEdge(self.storage, source, target, edge_type, key)


storage = Storage()
for nid in ("1", "2", "3"):
    storage.add_node(nid)
storage.add_edge("1", "2", "CONNECTS")
storage.add_edge("2", "3", "CONNECTS")
storage.set_node_property("3", "name:str", "leaf")
graph = MyGraph(storage)
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
print([n.node_id for n in graph.descendants(graph.node("1"), max_depth=1)])  # ['2']
print(graph.first_node(lambda n: n.name == "leaf").node_id)  # 3
```

## Open Gaps

None.
