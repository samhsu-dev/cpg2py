# Storage Design

Rules the [storage](glossary-graph.md#storage) obeys: [model.md](model.md). `GraphBase` and `GraphBuilder`: [design-storage-base-layer.md](design-storage-base-layer.md). The functions that read a file into a storage and write a storage to a file: [design-formats.md](design-formats.md). Queriers over a storage: [design-querier.md](design-querier.md).

## Design Overview

- **Classes**: `Storage`
- **Relationships**: `Storage` contains one `GraphBase` (its [base layer](glossary-graph.md#base-layer)) and its own [delta layer](glossary-graph.md#delta-layer); `GraphQuerier`, `NodeQuerier` and `EdgeQuerier` each hold one `Storage`; `load_storage` creates a `Storage`.
- **Abstract**: none
- **Exceptions**: `Storage.nodes` and `Storage.edges` raise `RuntimeError`; `Storage.add_edge` and the node property methods raise `NodeNotFoundError`, and the edge property methods raise `EdgeNotFoundError` (both defined in [design-querier.md](design-querier.md)); `Storage.add_edge` and every method with a parameter `edge_id` raise `ValueError`.
- **Dependency roles**: Facade over both layers: `Storage`.

Module layout: `src/cpg2py/_abc/storage.py` holds `Storage` with the methods that change it and gives `EdgeId` under its name; `src/cpg2py/_abc/_storage_reads.py` holds `StorageReads`, the base class of `Storage` with its state and the methods that read it; `src/cpg2py/_abc/_delta.py` holds the property dictionaries of the delta layer; `src/cpg2py/_abc/_edge_id.py` holds `EdgeId` and the conversion of an `edge_id` argument; `src/cpg2py/_abc/_edge_key.py` holds the edge key check.

The type alias `EdgeId = tuple[str, str, str, int]` names an [edge identifier](glossary-graph.md#edge-identifier) ([source](glossary-graph.md#source), [target](glossary-graph.md#target), [edge type](glossary-graph.md#edge-type), [edge key](glossary-graph.md#edge-key)). Every `Storage` method with a parameter `edge_id` also accepts the 3-tuple `(source, target, edge type)`, which names edge key `0`; every method that returns edge identifiers returns 4-tuples. `add_edge` takes the source, target, edge type and edge key as separate arguments, because the edge key may be left for the storage to choose; every other method takes the edge identifier that `add_edge` returned. A parameter `name` of a property method is the property key; `key` names only the edge key.

## Class / Type Specifications

### Storage

- **Responsibility**: holds one directed multigraph with a property dictionary per node and per edge as a base layer plus a delta layer, and merges both on every read.
- **Construction**: `Storage(base: GraphBase | None = None)`; without `base` the base layer is empty.
- **State** (private):
  - the `GraphBase`.
  - delta of nodes: the set of removed base node indices; for each base node index changed by a property write, its complete property dictionary; for each added node identifier, its property dictionary, in addition order.
  - delta of edges: the set of removed base edge indices; for each base edge index changed by a property write, its complete property dictionary; for each added edge identifier, its property dictionary, in addition order; for each node identifier, of a base node or an added node, that is the source or the target of an added edge, the list of its added outgoing and the list of its added incoming edge identifiers, in addition order.
  - a change counter that every structure change increments.
  - Every name of `Storage` that starts with one underscore belongs to the class, state and methods alike, and a subclass of `Storage` must not assign or define it: the attributes `_base`, `_type_index`, `_node_delta`, `_edge_delta`, `_added_nodes`, `_removed_nodes`, `_added_edges`, `_removed_edges`, `_added_out`, `_added_in` and `_changes`, which hold this state, and the methods `_base_node`, `_base_edge`, `_base_edge_id`, `_base_source`, `_check`, `_nodes`, `_edges`, `_out_edges`, `_in_edges`, `_free_key`, `_remove_added_edge` and `_remove_base_node`.
- **Input conversion**: every method converts a node identifier, the source, target and edge type of an edge identifier, and each property key with `str()` before use.
- **Property values**: the storage keeps each property value as the object it was given and returns that same object, without a copy. `set_node_properties` and `set_edge_properties` take the values out of the dictionary they receive and do not keep that dictionary; `node_properties` and `edge_properties` return a new dictionary whose values are the stored objects; `node_property` and `edge_property` return the stored object. A change made inside a mutable value, such as an item appended to a list, is therefore a change of the storage, for a value read from a graph file too, and it does not go through the delta layer.
- **Copies**: `copy.deepcopy(storage)` and `pickle.loads(pickle.dumps(storage))` give a storage that shares no state with the original and holds the same nodes and edges with equal properties, in the same order of `nodes`, `edges`, `out_edges` and `in_edges`; a later change of either storage leaves the other as it is. A property value takes part as `copy.deepcopy` and `pickle` treat it, so a storage with a value that `pickle` refuses raises what `pickle` raises.
- **Edge key check**: `add_edge` and every method with a parameter `edge_id` take the edge key through the function `edge_key` of `src/cpg2py/_abc/_edge_key.py`. It returns an `int` that is not a `bool` and not negative as it is, the integer of a `float` whose value is an integer, the integer of a `str` of one or more decimal digits (the text `str.isdecimal` accepts, of any length), and the integer of any other object with `__index__`; it raises `ValueError` for a `bool`, a negative number, a `float` with a fraction, an infinity or a NaN, any other text and any other value. `EdgeQuerier` and the readers of the JSON file and of the phpjoern edge CSV file call the same function.
- **Edge identifier check**: a parameter `edge_id` is a `tuple` of three or four items; a tuple of another length and a value that is not a tuple, a list or a string included, raise `ValueError`.
- **Errors**: a method with no Errors entry raises no exception of its own, apart from the `ValueError` of the two checks above, which `add_edge` and every method with a parameter `edge_id` raise before they read or change the storage. `add_node`, `remove_node` and `remove_edge` report by their return value whether they changed the storage; every property method raises when its node or edge is absent.
- **Node lookup**: a node identifier names a base node when `index` holds it and its index is not removed, and an added node when the delta holds it; never both.
- **Edge lookup**: an edge identifier names a base edge when its source is a base node and the outgoing slice of that node holds an edge index with the same target, edge type and edge key that is not removed; it names an added edge when the delta holds it.

Structure methods:

- **`add_node(node_id: str) -> bool`**
  - **Behavior:** adds a node with no properties to the delta layer.
  - **Input:** `node_id`, the node identifier.
  - **Output:** `True` when the node was added, `False` when it exists.
- **`contains_node(node_id: str) -> bool`**
  - **Behavior:** tests whether the node exists.
  - **Input:** `node_id`, the node identifier.
  - **Output:** whether the node exists.
- **`add_edge(source: str, target: str, edge_type: str, key: int | None = None) -> EdgeId`**
  - **Behavior:** with `key = None`, adds an edge under the smallest edge key not held by an edge with the same source, target and edge type. With an edge key, adds the edge under that key, or changes nothing when the storage holds an edge with that edge identifier. An added edge has no properties; it goes to the delta layer and is appended to the added outgoing edges of its source and the added incoming edges of its target.
  - **Input:** `source` and `target`, the node identifiers; `edge_type`, the edge type; `key`, the edge key or `None`.
  - **Output:** the edge identifier of the added edge, or of the held edge when nothing was added.
  - **Errors:** `ValueError` when the edge key check refuses `key`, tested before the nodes; `NodeNotFoundError` when `source` or `target` is not a node, naming `source` when both are absent; the storage stays unchanged.
- **`contains_edge(edge_id: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** tests whether the edge exists.
  - **Input:** `edge_id`, the edge identifier.
  - **Output:** whether the edge exists.
- **`out_edges(node_id: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose source is `node_id`: for a base node, the edges of its outgoing slice that are not removed, then its added outgoing edges.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`in_edges(node_id: str) -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the edges whose target is `node_id`: for a base node, the edges of its incoming slice that are not removed, in slice order, then its added incoming edges in addition order.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the edge identifiers, a self-loop once; nothing for an unknown node.
- **`successors(node_id: str) -> Iterable[str]`**
  - **Behavior:** takes the target of each edge `out_edges` yields.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the target node identifiers.
- **`predecessors(node_id: str) -> Iterable[str]`**
  - **Behavior:** takes the source of each edge `in_edges` yields.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the source node identifiers.
- **`nodes() -> Iterable[str]`**
  - **Behavior:** lazily yields the base nodes that are not removed in node index order, then the added nodes in addition order.
  - **Input:** none.
  - **Output:** the node identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`edges() -> Iterable[EdgeId]`**
  - **Behavior:** lazily yields the base edges that are not removed in edge index order, then the added edges in addition order.
  - **Input:** none.
  - **Output:** the edge identifiers.
  - **Errors:** `RuntimeError` on the next item when a node or edge is added or removed after the iteration started.
- **`remove_node(node_id: str) -> bool`**
  - **Behavior:** removes the node, its property dictionary and every edge whose source or target it is.
  - **Input:** `node_id`, the node identifier.
  - **Output:** `True` when the node was removed, `False` when it is absent.
- **`remove_edge(edge_id: EdgeId | tuple[str, str, str]) -> bool`**
  - **Behavior:** removes the edge; the edge keys of the other edges stay unchanged.
  - **Input:** `edge_id`, the edge identifier.
  - **Output:** `True` when the edge was removed, `False` when it is absent.
- **`node_count() -> int`** and **`edge_count() -> int`**
  - **Behavior:** count the nodes and the edges of the merged state without iterating them.
  - **Input:** none.
  - **Output:** the count.

Property methods:

- **`set_node_properties(node_id: str, properties: dict[str, Any]) -> None`**
  - **Behavior:** merges `properties` into the node's dictionary, overwriting equal keys; for a base node the first write copies its base properties into the delta layer.
  - **Input:** `node_id`, the node identifier; `properties`, the properties to merge.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`node_properties(node_id: str) -> dict[str, Any]`**
  - **Behavior:** returns a new dictionary of the node's properties; adding, replacing or removing a key of it leaves the storage unchanged, while its values are the stored objects (Property values above).
  - **Input:** `node_id`, the node identifier.
  - **Output:** the dictionary.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`set_node_property(node_id: str, name: str, value: Any) -> None`**
  - **Behavior:** sets one property, as `set_node_properties` does for one key.
  - **Input:** `node_id`, the node identifier; `name`, the property key; `value`, the property value.
  - **Output:** none.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`node_property(node_id: str, name: str) -> Any | None`**
  - **Behavior:** reads one property without building the dictionary.
  - **Input:** `node_id`, the node identifier; `name`, the property key.
  - **Output:** the value, or `None` when the node lacks the key.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`set_edge_properties`, `edge_properties`, `set_edge_property`, `edge_property`**
  - **Behavior:** the same four operations on an edge.
  - **Input:** `edge_id: EdgeId | tuple[str, str, str]` in place of `node_id`; the other parameters as above.
  - **Output:** as above, with "edge" in place of "node".
  - **Errors:** `EdgeNotFoundError` when the edge is absent.

Text form:

- **`repr(storage)`**
  - **Behavior:** formats the node count and the edge count.
  - **Input:** none.
  - **Output:** `Storage(nodes=<node count>, edges=<edge count>)`.

## Exception / Error Types

- `RuntimeError` — the storage changed while `nodes` or `edges` was iterated.
- `NodeNotFoundError`, `EdgeNotFoundError` — a property method or `add_edge` names a node or an edge the storage does not hold.
- `ValueError` — the edge key check refuses an edge key, or the edge identifier check refuses a parameter `edge_id`.

## Caller Examples

```python
from cpg2py import CpgGraph, Storage, load_storage, save_json

storage = Storage()
storage.add_node("1")
storage.add_node("2")
storage.set_node_property("1", "name", "main")
first = storage.add_edge("1", "2", "PARENT_OF")  # ('1', '2', 'PARENT_OF', 0)
storage.set_edge_property(first, "type", "PARENT_OF")
second = storage.add_edge("1", "2", "PARENT_OF")  # ('1', '2', 'PARENT_OF', 1)
same = storage.add_edge("1", "2", "PARENT_OF", key=0)  # first; nothing added
save_json(storage, "graph.json")

graph = CpgGraph(load_storage("graph.json"))
print([n.node_id for n in graph.children(graph.node("1"))])  # ['2']
```

## Open Gaps

- Performance risk: `contains_edge`, the edge property methods and `remove_edge` on a base edge scan the outgoing slice of the source; a node with many outgoing edges makes each call linear in that count.
