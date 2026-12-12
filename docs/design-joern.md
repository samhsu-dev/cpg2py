# Joern Querier Design

The [Joern graph querier](glossary-formats.md#joern-graph-querier) over a storage read from a Joern graph file format. Base classes: [design-querier.md](design-querier.md); reading and writing graph files: [design-formats.md](design-formats.md); node labels and the `CALL` relation: [model.md](model.md).

## Design Overview

- **Classes**: `JoernGraph`, `JoernNode`, `JoernEdge`
- **Relationships**: `JoernGraph` extends `GraphQuerier[JoernNode, JoernEdge]`; `JoernNode` extends `NodeQuerier`; `JoernEdge` extends `EdgeQuerier`; `JoernGraph` holds one `JoernSchema`; `load_joern_graph` calls `load_storage` and returns a `JoernGraph`; `JoernGraph.save` calls `save_flatgraph`.
- **Abstract**: none
- **Exceptions**: `JoernGraph` raises `NodeNotFoundError` and `EdgeNotFoundError` ([design-querier.md](design-querier.md)), `ValueError` from `add_call_edge`, and what `save_flatgraph` raises.
- **Dependency roles**: Orchestrator: `JoernGraph`. Data views: `JoernNode`, `JoernEdge`. Helper: `load_joern_graph`.

Module layout: `src/cpg2py/_joern/` holds `graph.py`, `node.py` and `edge.py`.

## Class / Type Specifications

### JoernGraph

- **Responsibility**: queries a Joern CPG by [node label](glossary-graph.md#node-label), follows its `CALL` edges and adds `CALL` edges.
- **Construction**: `JoernGraph(storage: Storage, *, schema: JoernSchema | None = None)`, with `schema` passed by keyword; without `schema` the graph querier holds `JoernSchema.bundled()`.
- **State**: the storage; the [Joern schema](glossary-formats.md#joern-schema) it was created with, read through the property `schema`.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`node(node_id: str) -> JoernNode`** and **`edge(source: str, target: str, edge_type: str, key: int = 0) -> JoernEdge`**
  - **Behavior:** create the querier.
  - **Errors:** `NodeNotFoundError`, `EdgeNotFoundError` when the element is absent.
- **`nodes_by_label(label: str) -> Iterable[JoernNode]`**
  - **Behavior:** `nodes` with the condition `node.label == label`.
  - **Output:** the nodes of that label in storage order.
- **`calls() -> Iterable[JoernNode]`** and **`methods() -> Iterable[JoernNode]`**
  - **Behavior:** `nodes_by_label("CALL")` and `nodes_by_label("METHOD")`.
- **`callees(call: JoernNode) -> Iterable[JoernNode]`**
  - **Behavior:** `successors` over edges of edge type `CALL`.
  - **Output:** the `METHOD` nodes the call site may invoke.
- **`callers(method: JoernNode) -> Iterable[JoernNode]`**
  - **Behavior:** `predecessors` over edges of edge type `CALL`.
  - **Output:** the `CALL` nodes that may invoke the method.
- **`add_call_edge(call: JoernNode, method: JoernNode) -> JoernEdge`**
  - **Behavior:** adds the edge `(call, method, "CALL", 0)` unless an edge with that source, target and edge type exists, in which case it adds nothing.
  - **Input:** `call`, a node of label `CALL`; `method`, a node of label `METHOD`.
  - **Output:** the `CALL` edge between them.
  - **Errors:** `ValueError` when `call` is not labelled `CALL` or `method` is not labelled `METHOD`.
- **`save(path: Path | str) -> dict[str, str]`**
  - **Behavior:** `save_flatgraph(self.storage, path, schema=self.schema)`: the file is checked and written with the schema the graph querier holds.
  - **Output:** the map of changed node identifiers.
  - **Errors:** what `save_flatgraph` raises.

### JoernNode

- **Responsibility**: reads the Joern node properties under typed names.
- **Input**: each accessor is a property with no input.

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

| Accessor | Property key | Output |
|----------|--------------|--------|
| `variable -> str \| None` | `VARIABLE` | the variable of a `REACHING_DEF` edge |

## Function Specifications

- **`load_joern_graph(path: Path | str, format: GraphFormat | str | None = None, *, schema: JoernSchema | None = None) -> JoernGraph`** (`cpg2py`) — Responsibility: loads a Joern graph file into a `JoernGraph`.
  - **Behavior:** takes `schema` or `JoernSchema.bundled()`, reads the file with `load_storage(path, format, schema=schema)` and returns `JoernGraph(storage, schema=schema)`, so that `JoernGraph.save` writes with the schema the file was read with.
  - **Input:** `path`, the graph file or folder; `format`, a `GraphFormat` or its value, or `None` to detect it; `schema`, the Joern schema.
  - **Output:** the graph querier.
  - **Errors:** what `load_storage` raises.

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
