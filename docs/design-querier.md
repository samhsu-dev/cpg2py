# Querier Design

The generic [graph querier](glossary-graph.md#graph-querier), [node querier](glossary-graph.md#node-querier) and [edge querier](glossary-graph.md#edge-querier) base classes. Concepts: [concept.md](concept.md); rules they obey: [model.md](model.md); the storage they read: [design-storage.md](design-storage.md); the CPG subclasses: [design-cpg.md](design-cpg.md).

## Design Overview

- **Classes**: `AbcGraphQuerier`, `AbcNodeQuerier`, `AbcEdgeQuerier`
- **Relationships**: each of the three holds one `Storage`; `AbcGraphQuerier` creates instances of its node and edge type parameters; `CpgGraph` extends `AbcGraphQuerier[CpgNode, CpgEdge]`, `CpgNode` extends `AbcNodeQuerier`, `CpgEdge` extends `AbcEdgeQuerier`.
- **Abstract**: `AbcGraphQuerier` (implemented by `CpgGraph`); `AbcNodeQuerier` (extended by `CpgNode`) and `AbcEdgeQuerier` (extended by `CpgEdge`) declare no abstract method, so a subclass with no additions is instantiable.
- **Exceptions**: `CPGError` extends `Exception`; `NodeNotFoundError` extends `CPGError`, raised by `AbcNodeQuerier`; `EdgeNotFoundError` extends `CPGError`, raised by `AbcEdgeQuerier`.
- **Dependency roles**: Orchestrator: `AbcGraphQuerier`. Data views: `AbcNodeQuerier`, `AbcEdgeQuerier`.

## Class Specifications

### AbcGraphQuerier[_GenericNode, _GenericEdge]

- **Responsibility**: retrieves, filters and traverses nodes and edges of one storage, typed by its node querier type `_GenericNode` (bound `AbcNodeQuerier`) and edge querier type `_GenericEdge` (bound `AbcEdgeQuerier`).
- **State**: the storage; `maxdepth`, the traversal depth limit.
- **Class attributes**: `NodeCondition = Callable[[_GenericNode], bool]` and `EdgeCondition = Callable[[_GenericEdge], bool]`, the types of a [node condition](glossary-graph.md#node-condition) and an [edge condition](glossary-graph.md#edge-condition). Every condition parameter defaults to a predicate that accepts everything.
- **Skipped results**: `nodes`, `edges`, `succ` and `prev` skip a `None` (or otherwise false) result of `node` or `edge`; an exception from `node` or `edge` propagates.
- **Laziness**: `nodes`, `edges`, `succ`, `prev`, `descendants` and `ancestors` are generators; they read the storage while the caller iterates.
- **Depth limit**: with `maxdepth = -1` the search of `descendants` and `ancestors` is unbounded; with `maxdepth = k ≥ 1` it yields the nodes at distance 1 to `k − 1` from `src`; with `maxdepth = 0` it yields nothing.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(target: Storage, maxdepth: int = -1) -> None`**
  - **Behavior:** stores both arguments.
  - **Input:** `target`, the storage; `maxdepth`, the depth limit, where `-1` means no limit.
  - **Output:** none.
- **`storage -> Storage`** (property)
  - **Behavior:** returns the storage.
  - **Input:** none.
  - **Output:** the storage given at construction.
- **`node(whose_id_is: str) -> _GenericNode | None`** (abstract)
  - **Behavior:** creates the node querier for a node identifier. The base methods call it by keyword, so an override keeps the parameter name `whose_id_is`.
  - **Input:** `whose_id_is`, the node identifier.
  - **Output:** the node querier, or `None` when the subclass reports an absent node that way.
- **`edge(fid: str, tid: str, eid: str, key: int = 0) -> _GenericEdge | None`** (abstract)
  - **Behavior:** creates the edge querier for source `fid`, target `tid`, edge type `eid` and [edge key](glossary-graph.md#edge-key) `key`. The base methods pass all four components by position.
  - **Input:** `fid`, `tid`, the source and target node identifiers; `eid`, the edge type; `key`, the edge key.
  - **Output:** the edge querier, or `None` when the subclass reports an absent edge that way.
- **`nodes(who_satisifies: NodeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** iterates the node identifiers of the storage, calls `node` on each and keeps the node queriers the condition accepts.
  - **Input:** `who_satisifies`, the node condition.
  - **Output:** the accepted node queriers in storage insertion order.
- **`first_node(who_satisifies: NodeCondition = ...) -> _GenericNode | None`**
  - **Behavior:** takes the first node `nodes` yields.
  - **Input:** `who_satisifies`, the node condition.
  - **Output:** the node querier, or `None` when none is accepted.
- **`edges(who_satisifies: EdgeCondition = ...) -> Iterable[_GenericEdge]`**
  - **Behavior:** iterates the edge identifiers of the storage, calls `edge` on each and keeps the edge queriers the condition accepts.
  - **Input:** `who_satisifies`, the edge condition.
  - **Output:** the accepted edge queriers in storage insertion order.
- **`succ(of: _GenericNode, who_satisifies: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each outgoing edge of `of` whose edge querier the condition accepts, creates the node querier of its target.
  - **Input:** `of`, the node querier to start from; `who_satisifies`, the edge condition.
  - **Output:** the target node queriers.
- **`prev(of: _GenericNode, who_satisifies: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** for each incoming edge of `of` whose edge querier the condition accepts, creates the node querier of its source.
  - **Input:** `of`, the node querier to start from; `who_satisifies`, the edge condition.
  - **Output:** the source node queriers.
- **`descendants(src: _GenericNode, condition: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** breadth-first search over `succ` with `condition`, limited by `maxdepth`.
  - **Input:** `src`, the node querier to start from; `condition`, the edge condition.
  - **Output:** each reachable node querier once, level by level, never `src` itself.
- **`ancestors(src: _GenericNode, condition: EdgeCondition = ...) -> Iterable[_GenericNode]`**
  - **Behavior:** the same search over `prev`.
  - **Input:** `src`, the node querier to start from; `condition`, the edge condition.
  - **Output:** each reachable node querier once, level by level, never `src` itself.

### AbcNodeQuerier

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
- **`properties -> dict[str, Any] | None`** (property)
  - **Behavior:** reads the property dictionary of the node from the storage.
  - **Input:** none.
  - **Output:** a copy of the property dictionary, or `None` once the node is removed.
- **`get_property(*prop_names: str) -> Any | None`**
  - **Behavior:** tries the names in order. Several names cover schema variations such as `lineno:int` and `lineno`.
  - **Input:** `prop_names`, the property names to try.
  - **Output:** the first value that is not `None`; `None` when none matches.
- **`set_property(key: str, value: Any) -> bool`**
  - **Behavior:** sets one property.
  - **Input:** `key`, the property key; `value`, the property value.
  - **Output:** `True` when set, `False` when the node is absent.
- **`set_properties(props: dict[str, Any]) -> bool`**
  - **Behavior:** merges `props` into the properties.
  - **Input:** `props`, the properties to merge.
  - **Output:** `True` when merged, `False` when the node is absent.

### AbcEdgeQuerier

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
  - **Behavior:** as in `AbcNodeQuerier`, on the edge.
  - **Input:** as in `AbcNodeQuerier`.
  - **Output:** as in `AbcNodeQuerier`, with "edge" in place of "node".

## Exception / Error Types

- **`CPGError(Exception)`** — base class of every cpg2py error.
- **`NodeNotFoundError(node_id: str, message: str | None = None)`** — a node identifier names no node; attribute `node_id`; default message `Node with id '<node_id>' not found in graph`.
- **`EdgeNotFoundError(from_id: str, to_id: str, edge_type: str, message: str | None = None, key: int = 0)`** — an edge identifier names no edge; attributes `from_id`, `to_id`, `edge_type`, `key`.

## Caller Examples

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
storage.add_edge(("1", "2", "CONNECTS"))
storage.add_edge(("2", "3", "CONNECTS"))
storage.set_node_prop("3", "name:str", "leaf")
graph = MyGraph(storage)
print([n.node_id for n in graph.descendants(graph.node("1"))])  # ['2', '3']
print(graph.first_node(lambda n: n.name == "leaf").node_id)  # 3
```

## Open Gaps

- Does `maxdepth = k` mean that the search yields nodes up to distance `k`? It yields nodes up to distance `k − 1`.
