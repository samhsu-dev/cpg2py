# Joern Querier Design

The [Joern graph querier](glossary-formats.md#joern-graph-querier) over a storage read from a Joern graph file format. Base classes: [design-querier.md](design-querier.md); reading and writing graph files: [design-formats.md](design-formats.md); node labels and the `CALL` relation: [model.md](model.md).

## Design Overview

- **Classes**: `JoernGraph`, `JoernNode`, `JoernEdge`
- **Relationships**: `JoernGraph` extends `GraphQuerier[JoernNode, JoernEdge]`; `JoernNode` extends `NodeQuerier`; `JoernEdge` extends `EdgeQuerier`; `JoernGraph` holds one `JoernSchema`; `load_joern_graph` calls `load_storage` and returns a `JoernGraph`; `JoernGraph.save` calls `save_flatgraph`.
- **Abstract**: none
- **Exceptions**: `JoernGraph` raises `NodeNotFoundError` and `EdgeNotFoundError` ([design-querier.md](design-querier.md)), `ValueError` for a node querier of another storage or a node label that `add_call_edge` refuses, and what `save_flatgraph` raises.
- **Dependency roles**: Orchestrator: `JoernGraph`. Data views: `JoernNode`, `JoernEdge`. Helper: `load_joern_graph`.

Module layout: `src/cpg2py/_joern/` holds `graph.py`, `node.py` and `edge.py`.

## Class / Type Specifications

### JoernGraph

- **Responsibility**: queries a Joern CPG by [node label](glossary-graph.md#node-label), follows its `CALL` edges and adds `CALL` edges.
- **Construction**: `JoernGraph(storage: Storage, *, schema: JoernSchema | None = None)`, with `schema` passed by keyword; without `schema` the graph querier holds `JoernSchema.bundled()`.
- **State**: the storage; the [Joern schema](glossary-formats.md#joern-schema) it was created with, read through the property `schema`. The storage is in the attribute `_storage` of `GraphQuerier` and the Joern schema in the attribute `_schema`; every name of `JoernGraph`, `JoernNode` and `JoernEdge` that starts with one underscore belongs to the class, state and methods alike, and a subclass must not assign or define it. These names are `_schema` and those of their base classes ([design-querier.md](design-querier.md), State); `JoernNode` and `JoernEdge` add none.
- **Class attributes**: `EdgeCondition = Callable[[JoernEdge], bool]`, the [edge condition](glossary-graph.md#edge-condition) type of its methods.
- **Errors**: `callees` and `callers` apply the [storage test](design-querier.md#nodequerier) at the call and raise `ValueError` for a node querier of another storage. A method without a listed error raises no exception of its own.

Methods:

- **`node(node_id: str) -> JoernNode`**
  - **Behavior:** creates the node querier.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the node querier.
  - **Errors:** `NodeNotFoundError` when the storage has no such node.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> JoernEdge`**
  - **Behavior:** creates the edge querier.
  - **Input:** `source`, `target`, the source and target node identifiers; `edge_type`, the edge type; `key`, the edge key.
  - **Output:** the edge querier.
  - **Errors:** `EdgeNotFoundError` when the storage has no such edge; `ValueError` when the edge key check of [design-storage.md](design-storage.md) refuses `key`.
- **`nodes_by_label(label: str) -> Iterable[JoernNode]`**
  - **Behavior:** `nodes` with the condition `node.label == label`.
  - **Input:** `label`, the node label.
  - **Output:** the nodes of that label in storage order.
- **`calls() -> Iterable[JoernNode]`**
  - **Behavior:** `nodes_by_label("CALL")`.
  - **Input:** none.
  - **Output:** the nodes of label `CALL` in storage order.
- **`methods() -> Iterable[JoernNode]`**
  - **Behavior:** `nodes_by_label("METHOD")`.
  - **Input:** none.
  - **Output:** the nodes of label `METHOD` in storage order.
- **`callees(call: JoernNode) -> Iterable[JoernNode]`**
  - **Behavior:** follows the outgoing edges of `call` of edge type `CALL` and yields the target of each, lazily; a target that several parallel `CALL` edges reach is yielded once, at its first edge. The node label of a target is not tested.
  - **Input:** `call`, the call site.
  - **Output:** the nodes the call site may invoke, each once, in the storage order of the first `CALL` edge to each; in a graph Joern wrote they are `METHOD` nodes.
- **`callers(method: JoernNode) -> Iterable[JoernNode]`**
  - **Behavior:** the same over the incoming edges of `method` and their sources.
  - **Input:** `method`, the method.
  - **Output:** the nodes that may invoke the method, each once, in the storage order of the first `CALL` edge from each; in a graph Joern wrote they are `CALL` nodes.
- **`add_call_edge(call: JoernNode, method: JoernNode) -> JoernEdge`**
  - **Behavior:** adds the edge `(call, method, "CALL", 0)` unless an edge with that source, target and edge type exists under any edge key, in which case it adds nothing.
  - **Input:** `call`, a node of label `CALL`; `method`, a node of label `METHOD`; both node queriers of the storage of this graph querier.
  - **Output:** the added edge; when nothing was added, the existing `CALL` edge from `call` to `method` with the smallest edge key.
  - **Errors:** `ValueError` when `call` or `method` is a node querier of another storage (the storage test of [design-querier.md](design-querier.md)), tested at the call before either node label. The method also raises `ValueError` when `call` is not labelled `CALL` or `method` is not labelled `METHOD`. The storage stays unchanged.
- **`save(path: Path | str) -> dict[str, str]`**
  - **Behavior:** `save_flatgraph(self.storage, path, schema=self.schema)`: the file is checked and written with the schema the graph querier holds.
  - **Output:** the map of changed node identifiers.
  - **Errors:** what `save_flatgraph` raises.

### JoernNode

- **Responsibility**: reads the Joern node properties under typed names.
- **Input and errors**: each accessor is a property with no input and raises `NodeNotFoundError` once the node is removed.

| Accessor | Property key | Output |
|----------|--------------|--------|
| `label -> str \| None` | `label` | the node label |
| `name -> str \| None` | `NAME` | value |
| `full_name -> str \| None` | `FULL_NAME` | value |
| `method_full_name -> str \| None` | `METHOD_FULL_NAME` | value |
| `signature -> str \| None` | `SIGNATURE` | value |
| `code -> str \| None` | `CODE` | value |
| `filename -> str \| None` | `FILENAME` | value |
| `line_number -> int \| None` | `LINE_NUMBER` | value |

### JoernEdge

- **Responsibility**: reads the Joern edge property.
- **Input and errors**: the accessor is a property with no input and raises `EdgeNotFoundError` once the edge is removed.

| Accessor | Property key | Output |
|----------|--------------|--------|
| `variable -> str \| None` | `VARIABLE` | the variable of a `REACHING_DEF` edge |

## Function Specifications

- **`load_joern_graph(path: Path | str, graph_format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> JoernGraph`** (`cpg2py`) — Responsibility: loads a Joern graph file into a `JoernGraph`.
  - **Behavior:** takes `schema` or `JoernSchema.bundled()`, reads the file with `load_storage(path, graph_format, schema=schema)` and returns `JoernGraph(storage, schema=schema)`, so that `JoernGraph.save` writes with the schema the file was read with.
  - **Input:** `path`, the graph file or folder; `graph_format`, a `GraphFormat` or its value, or `None` to detect it; `schema`, the Joern schema.
  - **Output:** the graph querier.
  - **Errors:** what `load_storage` raises.

## Exception / Error Types

- `NodeNotFoundError`, `EdgeNotFoundError` — a node identifier or an edge identifier names no element of the storage ([design-querier.md](design-querier.md)).
- `ValueError` — a graph querier method receives a node querier of another storage, or `add_call_edge` receives a `call` without the label `CALL` or a `method` without the label `METHOD`.
- The errors of `save_flatgraph` and `load_storage` pass through `JoernGraph.save` and `load_joern_graph` unchanged ([design-formats.md](design-formats.md) Exception / Error Types).

## Caller Examples

```python
from cpg2py import load_joern_graph

graph = load_joern_graph("out/cpg.bin")
unresolved = [c for c in graph.calls() if not any(graph.callees(c))]
logout = "auth/admin_logout.php:<global>"
target = next(m for m in graph.methods() if m.full_name == logout)
graph.add_call_edge(unresolved[0], target)
graph.save("out/cpg.bin")
```
