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
- **`__init__(target: Storage, maxdepth: int = -1) -> None`** — stores both; `-1` means no depth limit.
- **`storage -> Storage`** (property) — the storage.
- **`node(whose_id_is: str) -> _GenericNode | None`** (abstract) — the node querier for a node identifier. The base methods call it by keyword, so an override keeps the parameter name `whose_id_is`.
- **`edge(fid: str, tid: str, eid: str) -> _GenericEdge | None`** (abstract) — the edge querier for source `fid`, target `tid` and edge type `eid`.
- **`nodes(who_satisifies: NodeCondition = ...) -> Iterable[_GenericNode]`** — yields, in storage insertion order, each node querier that `node` returns and the condition accepts.
- **`first_node(who_satisifies: NodeCondition = ...) -> _GenericNode | None`** — the first node `nodes` yields, or `None`.
- **`edges(who_satisifies: EdgeCondition = ...) -> Iterable[_GenericEdge]`** — yields, in storage insertion order, each edge querier that `edge` returns and the condition accepts.
- **`succ(of: _GenericNode, who_satisifies: EdgeCondition = ...) -> Iterable[_GenericNode]`** — for each outgoing edge of `of` whose edge querier the condition accepts, yields the node querier of its target.
- **`prev(of: _GenericNode, who_satisifies: EdgeCondition = ...) -> Iterable[_GenericNode]`** — for each incoming edge of `of` whose edge querier the condition accepts, yields the node querier of its source.
- **`descendants(src: _GenericNode, condition: EdgeCondition = ...) -> Iterable[_GenericNode]`** — breadth-first search over `succ` with `condition`; yields each reachable node once, level by level, never `src` itself.
- **`ancestors(src: _GenericNode, condition: EdgeCondition = ...) -> Iterable[_GenericNode]`** — the same search over `prev`.
- **Depth limit**: with `maxdepth = -1` the search is unbounded; with `maxdepth = k ≥ 1` it yields the nodes at distance 1 to `k − 1` from `src`; with `maxdepth = 0` it yields nothing.
- **Skipped results**: `nodes`, `edges`, `succ` and `prev` skip a `None` (or otherwise false) result of `node` or `edge`; an exception from `node` or `edge` propagates.
- **Laziness**: all iterables above are generators; they read the storage while the caller iterates.

### AbcNodeQuerier

- **Responsibility**: reads and writes the properties of one node.
- **State**: the storage; the node identifier.
- **`__init__(graph: Storage, nid: str) -> None`** — stores `str(nid)`; raises `NodeNotFoundError` when the storage has no such node.
- **`node_id -> str`** (property) — the node identifier.
- **`properties -> dict[str, Any] | None`** (property) — the stored property dictionary of the node, or `None` once the node is removed.
- **`get_property(*prop_names: str) -> Any | None`** — the first value that is not `None` among the given property names, tried in order; `None` when none matches. Several names cover schema variations such as `lineno:int` and `lineno`.
- **`set_property(key: str, value: Any) -> bool`** — sets one property; `False` when the node is absent.
- **`set_properties(props: dict[str, Any]) -> bool`** — merges `props` into the properties; `False` when the node is absent.

### AbcEdgeQuerier

- **Responsibility**: reads and writes the properties of one edge.
- **State**: the storage; the edge identifier.
- **`__init__(graph: Storage, f_nid: str, t_nid: str, e_type: str) -> None`** — stores `(str(f_nid), str(t_nid), str(e_type))`; raises `EdgeNotFoundError` when the storage has no such edge.
- **`edge_id -> tuple[str, str, str]`**, **`from_nid -> str`**, **`to_nid -> str`**, **`edge_type -> str`** (properties) — the [edge identifier](glossary-graph.md#edge-identifier) and its three components.
- **`properties`**, **`get_property`**, **`set_property`**, **`set_properties`** — as in `AbcNodeQuerier`, on the edge.

## Exception / Error Types

- **`CPGError(Exception)`** — base class of every cpg2py error.
- **`NodeNotFoundError(node_id: str, message: str | None = None)`** — a node identifier names no node; attribute `node_id`; default message `Node with id '<node_id>' not found in graph`.
- **`EdgeNotFoundError(from_id: str, to_id: str, edge_type: str, message: str | None = None)`** — an edge identifier names no edge; attributes `from_id`, `to_id`, `edge_type`.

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

    def edge(self, fid: str, tid: str, eid: str) -> MyEdge:
        return MyEdge(self.storage, fid, tid, eid)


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
