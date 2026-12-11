# Storage Design

Rules the [storage](glossary-graph.md#storage) obeys and the JSON file layout: [model.md](model.md). Readers and the flatgraph writer that fill and read a storage: [design-formats.md](design-formats.md). Queriers over a storage: [design-querier.md](design-querier.md).

## Design Overview

- **Classes**: `Storage`, `GraphBase`, `GraphBuilder`
- **Relationships**: `Storage` contains one `GraphBase` (its [base layer](glossary-graph.md#base-layer)) and its own [delta layer](glossary-graph.md#delta-layer); `GraphBuilder` creates a `GraphBase`; every reader of [design-formats.md](design-formats.md) fills a `GraphBuilder`; `AbcGraphQuerier`, `AbcNodeQuerier` and `AbcEdgeQuerier` each hold one `Storage`; `storage_from_json` creates a `Storage`.
- **Abstract**: none
- **Exceptions**: `Storage.load_json` and `storage_from_json` raise `OSError`, `ValueError` and `KeyError`; `Storage.save_json` raises `OSError` and `TypeError`; `GraphBuilder.add_edge` raises `KeyError`; `GraphBuilder.freeze` raises `ValueError`.
- **Dependency roles**: Data holders: `GraphBase`. Builder: `GraphBuilder`. Facade over both layers: `Storage`. Helper: `storage_from_json`.

Module layout: `src/cpg2py/_abc/base.py` holds `GraphBase` and `GraphBuilder`; `src/cpg2py/_abc/storage.py` holds `Storage` and `EdgeId`; `src/cpg2py/_loaders.py` holds `storage_from_json`.

The type alias `EdgeId = tuple[str, str, str, int]` names an [edge identifier](glossary-graph.md#edge-identifier) (source, target, [edge type](glossary-graph.md#edge-type), [edge key](glossary-graph.md#edge-key)). Every `Storage` method that takes an edge identifier also accepts the 3-tuple `(source, target, edge type)`, which names edge key `0`; every method that returns edge identifiers returns 4-tuples.

## Class Specifications

### GraphBase

- **Responsibility**: holds one immutable graph in compressed sparse row form, so that a reader of a large graph file keeps one array entry per node and per edge instead of one dictionary per element.
- **State** (read-only after creation):
  - `ids: list[str]`, the node identifiers in node index order; `index: dict[str, int]`, the inverse map.
  - `node_keys: list[tuple[str, ...]]`, for each node index the property keys it holds, one shared tuple per distinct key set; `node_cols: dict[str, dict[int, Any]]`, for each property key the values by node index.
  - outgoing edges by source: `out_off: array('q')` of length node count + 1, and per edge index `out_dst: array('q')` (target node index), `out_typ: array('H')` (index into `types: list[str]`) and `out_key: array('I')` (edge key). The outgoing edges of node `i` are the edge indices `out_off[i]` to `out_off[i+1] - 1`; the source of an edge index is the node whose slice holds it.
  - incoming edges by target: `in_off: array('q')` and `in_edge: array('q')`, the edge indices whose target is each node, in the order `GraphBuilder.freeze` gives them; one entry per edge, so a supplied incoming order costs the base layer no extra array.
  - `edge_keys: list[tuple[str, ...]]` and `edge_cols: dict[str, dict[int, Any]]`, the edge properties by edge index in the layout of the node properties.
- **Methods**: none beyond field access; `Storage` reads the fields. Field access is the interface because the base layer is a data holder that only `Storage` and `GraphBuilder` use.

### GraphBuilder

- **Responsibility**: collects nodes and edges in file order and creates a `GraphBase`.
- **State** (private): the node identifiers and index map; the property values per key; the source, target, edge type and properties of each edge in addition order; the supplied incoming orders: one source node index per source that `add_in_edges` names, and the target, edge type and end of each `add_in_edges` call.
- **`add_node(nid: str, props: Mapping[str, Any]) -> int`**
  - **Behavior:** adds the node with node identifier `nid` and properties `props`, or merges `props` into the properties of the node with that identifier, overwriting equal keys.
  - **Output:** the node index.
- **`add_edge(src: str, dst: str, etype: str, props: Mapping[str, Any], key: int | None = None) -> None`**
  - **Behavior:** records the edge from node identifier `src` to `dst` with edge type `etype`, edge properties `props` and an optional edge key; `freeze` assigns its edge key when `key` is `None`.
  - **Errors:** `KeyError` when `src` or `dst` names no added node.
- **`add_in_edges(dst: str, etype: str, srcs: Iterable[str]) -> None`**
  - **Behavior:** records that the next incoming edges of node identifier `dst` in the base layer are edges of edge type `etype` from the source node identifiers `srcs`, in that order.
  - **Errors:** `KeyError` when `dst` or a source names no added node.
- **`freeze() -> GraphBase`**
  - **Behavior:** orders the edges by source node index with a stable counting sort, so that edges of one source keep their addition order; visits the edges of each source in addition order and gives an edge without a recorded key the smallest edge key that no earlier edge with the same source, target and edge type holds, so that without recorded keys each edge key is the count of those earlier edges; builds the incoming arrays with a second stable counting sort by target, which lists the incoming edges of each node in edge index order; then, for each node that `add_in_edges` named as a target, lists first the incoming edges those calls named, in call order and source order, where the k-th naming of a source and edge type takes the k-th edge from that source of that edge type in edge index order, followed by its other incoming edges in edge index order; shares one key tuple among nodes, and among edges, with the same property key set.
  - **Output:** the `GraphBase`. The builder is not used afterwards.
  - **Errors:** `ValueError` when a recorded key is held by an earlier edge with the same source, target and edge type, or when `add_in_edges` names more edges from a source of an edge type than the node has.

### Storage

- **Responsibility**: holds one directed multigraph with a property dictionary per node and per edge as a base layer plus a delta layer, merges both on every read, and reads and writes it as JSON.
- **Construction**: `Storage(base: GraphBase | None = None)`; without `base` the base layer is empty.
- **State** (private):
  - the `GraphBase`.
  - delta of nodes: the set of removed base node indices; for each base node index changed by a property write, its complete property dictionary; for each added node identifier, its property dictionary and its lists of added outgoing and incoming edge identifiers, in addition order.
  - delta of edges: the set of removed base edge indices; for each base edge index changed by a property write, its complete property dictionary; for each added edge identifier, its property dictionary in addition order; for each node identifier with an added edge, the added outgoing and incoming edge identifiers.
  - a change counter that every structure change increments.
- **Input conversion**: every method converts a node identifier, the source, target and edge type of an edge identifier, and each property key with `str()`, and the edge key with `int()`, before use.
- **Errors**: a method with no Errors entry raises no exception of its own; an absent node or edge is reported by the return value.
- **Node lookup**: a node identifier names a base node when `index` holds it and its index is not removed, and an added node when the delta holds it; never both.
- **Edge lookup**: an edge identifier names a base edge when its source is a base node and the outgoing slice of that node holds an edge index with the same target, edge type and edge key that is not removed; it names an added edge when the delta holds it.

Structure methods:

- **`add_node(nid: str) -> bool`**
  - **Behavior:** adds a node with no properties to the delta layer.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was added, `False` when it exists.
- **`contains_node(nid: str) -> bool`**
  - **Behavior:** tests whether the node exists.
  - **Input:** `nid`, the node identifier.
  - **Output:** whether the node exists.
- **`add_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** adds the edge with no properties to the delta layer and appends it to the added outgoing edges of its source and the added incoming edges of its target.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was added; `False` when the edge exists or its source or target is not a node.
- **`new_edge(src: str, dst: str, etype: str) -> EdgeId | None`**
  - **Behavior:** adds an edge as `add_edge` does, under the smallest edge key not held by an edge with the same source, target and edge type.
  - **Input:** the source and target node identifiers and the edge type.
  - **Output:** the edge identifier of the new edge, or `None` when the source or target is not a node.
- **`contains_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** tests whether the edge exists.
  - **Input:** `eid`, the edge identifier.
  - **Output:** whether the edge exists.
- **`out_edges(nid: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose source is `nid`: for a base node, the edges of its outgoing slice that are not removed, then its added outgoing edges.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`in_edges(nid: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose target is `nid`: for a base node, the edges of its incoming slice that are not removed, in slice order, then its added incoming edges in addition order.
  - **Input:** `nid`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`successors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the target of each edge `out_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the target node identifiers.
- **`predecessors(nid: str) -> Iterable[str]`**
  - **Behavior:** takes the source of each edge `in_edges` yields.
  - **Input:** `nid`, the node identifier.
  - **Output:** the source node identifiers.
- **`get_nodes() -> Iterable[str]`**
  - **Behavior:** lazily yields the base nodes that are not removed in node index order, then the added nodes in addition order.
  - **Input:** none.
  - **Output:** the node identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`get_edges() -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the base edges that are not removed in edge index order, then the added edges in addition order.
  - **Input:** none.
  - **Output:** the edge identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`remove_node(nid: str) -> bool`**
  - **Behavior:** removes the node, its property dictionary and every edge whose source or target it is.
  - **Input:** `nid`, the node identifier.
  - **Output:** `True` when the node was removed, `False` when it is absent.
- **`remove_edge(eid: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** removes the edge; the edge keys of the other edges stay unchanged.
  - **Input:** `eid`, the edge identifier.
  - **Output:** `True` when the edge was removed, `False` when it is absent.
- **`node_count() -> int`** and **`edge_count() -> int`**
  - **Behavior:** count the nodes and the edges of the merged state without iterating them.
  - **Input:** none.
  - **Output:** the count.

Property methods:

- **`set_node_props(node: str, props: dict[str, Any]) -> bool`**
  - **Behavior:** merges `props` into the node's dictionary, overwriting equal keys; for a base node the first write copies its base properties into the delta layer.
  - **Input:** `node`, the node identifier; `props`, the properties to merge.
  - **Output:** `True` when merged, `False` when the node is absent.
- **`get_node_props(node: str) -> dict[str, Any] | None`**
  - **Behavior:** returns a new dictionary of the node's properties; changing it leaves the storage unchanged.
  - **Input:** `node`, the node identifier.
  - **Output:** the dictionary, or `None` when the node is absent.
- **`set_node_prop(node: str, key: str, value: Any) -> bool`**
  - **Behavior:** sets one property, as `set_node_props` does for one key.
  - **Input:** `node`, the node identifier; `key`, the property key; `value`, the property value.
  - **Output:** `True` when set, `False` when the node is absent.
- **`get_node_prop(node: str, key: str) -> Any | None`**
  - **Behavior:** reads one property without building the dictionary.
  - **Input:** `node`, the node identifier; `key`, the property key.
  - **Output:** the value, or `None` when the node or key is absent.
- **`set_edge_props`, `get_edge_props`, `set_edge_prop`, `get_edge_prop`**
  - **Behavior:** the same four operations on an edge.
  - **Input:** `eid: EdgeId | tuple[str, str, str]` in place of `node`; the other parameters as above.
  - **Output:** as above, with "edge" in place of "node".

Persistence methods:

- **`save_json(path: Path | str) -> None`**
  - **Behavior:** writes the merged state as UTF-8 JSON with two-space indentation and non-ASCII characters unescaped, in the layout of [model.md](model.md) Cross-Structure Contracts; every edge object carries `"key"` and `"props"`.
  - **Input:** `path`, the file to write.
  - **Output:** none.
  - **Errors:** `OSError` when the file cannot be written; `TypeError` when a property value is not JSON-serializable.
- **`load_json(path: Path | str) -> None`**
  - **Behavior:** reads the file into a new `GraphBuilder`; an edge whose endpoint has no node entry creates that node with no properties; an edge object with `"key"` keeps that edge key. On success the new base layer replaces the base layer and the delta layer is cleared; on an error the storage stays unchanged.
  - **Input:** `path`, the file to read.
  - **Output:** none.
  - **Errors:** `OSError` when the file cannot be read; `json.JSONDecodeError` (a `ValueError`) on invalid JSON; `ValueError` when `"nodes"` or `"edges"` is missing or two edge objects name the same edge identifier; `KeyError` when an edge object lacks `"from"`, `"to"` or `"type"`.
- **`repr(storage)`**
  - **Behavior:** formats the node count and the edge count.
  - **Input:** none.
  - **Output:** `MultiDiGraph(nodes=<node count>, edges=<edge count>)`.

## Function Specifications

- **`storage_from_json(path: Path | str) -> Storage`** (`cpg2py`) — Responsibility: creates a `Storage` from a JSON file.
  - **Behavior:** creates an empty `Storage`, calls `load_json(path)` on it and returns it.
  - **Input:** `path`, the file to read.
  - **Output:** the populated `Storage`.
  - **Errors:** what `load_json` raises.

## Exception / Error Types

- `OSError` — a JSON file cannot be read or written.
- `ValueError` — the JSON text is invalid, lacks the top-level `"nodes"` or `"edges"` key, or names one edge identifier twice; `GraphBuilder.freeze` meets a recorded edge key held by an earlier edge of the same source, target and edge type, or an `add_in_edges` source with no edge left to name.
- `KeyError` — an edge object lacks `"from"`, `"to"` or `"type"`; `GraphBuilder.add_edge` or `add_in_edges` names a node it does not hold.
- `TypeError` — `save_json` meets a property value that is not JSON-serializable.
- `RuntimeError` — the storage changed while `get_nodes` or `get_edges` was iterated.

## Caller Examples

```python
from cpg2py import CpgGraph, Storage, storage_from_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.set_node_prop("1", "name", "main")
storage.add_edge(("1", "2", "PARENT_OF"))
storage.set_edge_prop(("1", "2", "PARENT_OF"), "type", "PARENT_OF")
second = storage.new_edge("1", "2", "PARENT_OF")  # ('1', '2', 'PARENT_OF', 1)
storage.save_json("graph.json")

graph = CpgGraph(storage_from_json("graph.json"))
print([n.id for n in graph.children(graph.node("1"))])  # ['2']
```

## Open Gaps

- Performance risk: `contains_edge`, `get_edge_props` and `remove_edge` on a base edge scan the outgoing slice of the source; a node with many outgoing edges makes each call linear in that count.
