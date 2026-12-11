# CPG Querier Design

The [graph querier](glossary-graph.md#graph-querier) for a [code property graph (CPG)](glossary-graph.md#code-property-graph-cpg) exported by Joern, its CSV loader and its TSV writer. Base classes: [design-querier.md](design-querier.md); storage: [design-storage.md](design-storage.md); mapping from a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) to a storage: [model.md](model.md) Cross-Structure Contracts.

## Design Overview

- **Classes**: `CpgGraph`, `CpgNode`, `CpgEdge`
- **Relationships**: `CpgGraph` extends `AbcGraphQuerier[CpgNode, CpgEdge]`; `CpgNode` extends `AbcNodeQuerier`; `CpgEdge` extends `AbcEdgeQuerier`; `load_cpg_graph` creates a `Storage` and returns a `CpgGraph` over it; `save_tsv` writes a `Storage` in the layout `load_cpg_graph` reads.
- **Abstract**: none
- **Exceptions**: `TopFileNotFoundError` extends `CPGError`, raised by `CpgGraph.topfile_node`; `CpgGraph` raises `NodeNotFoundError` and `EdgeNotFoundError` (defined in [design-querier.md](design-querier.md)).
- **Dependency roles**: Orchestrator: `CpgGraph`. Data views: `CpgNode`, `CpgEdge`. Helpers: `load_cpg_graph`, `save_tsv`, `get_logger`, `set_log_level`.

## Class Specifications

### CpgGraph

- **Responsibility**: queries a CPG through `CpgNode` and `CpgEdge`, with traversals along [CPG edge types](glossary-graph.md#cpg-edge-type).
- **State**: the storage; `maxdepth` fixed at `-1` (no depth limit).
- **Class attributes**: `EdgeCondition = Callable[[CpgEdge], bool]`, the [edge condition](glossary-graph.md#edge-condition) type of its methods.
- **Edge type test**: `children`, `parent`, `flow_to`, `flow_from` and `topfile_node` filter on `CpgEdge.type`, the edge's `type` property, not on `edge_type`. An edge without a `type` or `type:TYPE` property is never followed by them; `load_cpg_graph` sets the property from the `type` column.
- **Errors**: a method with no Errors entry raises no exception of its own.

Methods:

- **`__init__(target: Storage) -> None`**
  - **Behavior:** wraps the storage.
  - **Input:** `target`, the storage.
  - **Output:** none.
- **`node(whose_id_is: str) -> CpgNode`**
  - **Behavior:** creates the `CpgNode`. Any exception other than `NodeNotFoundError` during creation is logged and re-raised as `NodeNotFoundError`.
  - **Input:** `whose_id_is`, the node identifier.
  - **Output:** the `CpgNode`; never `None`.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`edge(fid: str, tid: str, eid: str, key: int = 0) -> CpgEdge`**
  - **Behavior:** creates the `CpgEdge`, with the same wrapping of other exceptions as `node`.
  - **Input:** `fid`, `tid`, the source and target node identifiers; `eid`, the edge type; `key`, the [edge key](glossary-graph.md#edge-key).
  - **Output:** the `CpgEdge`; never `None`.
  - **Errors:** `EdgeNotFoundError` when the edge is absent.
- **`succ(of: CpgNode, who_satisifies: EdgeCondition = ...) -> Iterable[CpgNode]`** and **`prev(...)`**
  - **Behavior:** the base traversals of `AbcGraphQuerier`, typed for `CpgEdge` conditions.
  - **Input:** `of`, the node to start from; `who_satisifies`, the edge condition.
  - **Output:** the target nodes for `succ`, the source nodes for `prev`.
- **`children(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `succ` over edges with `CpgEdge.type == "PARENT_OF"` that `extra` accepts.
  - **Input:** `of`, the parent node; `extra`, an additional edge condition.
  - **Output:** the child nodes.
- **`parent(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `prev` over the same edges.
  - **Input:** `of`, the child node; `extra`, an additional edge condition.
  - **Output:** the parent nodes.
- **`flow_to(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `succ` over edges with `CpgEdge.type == "FLOWS_TO"` that `extra` accepts.
  - **Input:** `of`, the node a value flows from; `extra`, an additional edge condition.
  - **Output:** the nodes the value flows to.
- **`flow_from(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `prev` over the same edges.
  - **Input:** `of`, the node a value flows to; `extra`, an additional edge condition.
  - **Output:** the nodes the value flows from.
- **`topfile_node(of_nid: str) -> CpgNode`**
  - **Behavior:** finds the [top file node](glossary-graph.md#top-file-node) of `of_nid`. It returns the node itself when its `type` is `File` or its `flags` contain `TOPLEVEL_FILE`; otherwise it calls itself on each predecessor over edges with `CpgEdge.type` in `PARENT_OF`, `ENTRY`, `EXIT`, in incidence order, and returns the first result. It logs the failure at level `ERROR`. `functools.lru_cache` (128 entries) keys results by graph and `of_nid`; the cache survives storage changes and keeps each graph alive until `CpgGraph.topfile_node.cache_clear()`.
  - **Input:** `of_nid`, the identifier of the node to start from.
  - **Output:** the top file node.
  - **Errors:** `NodeNotFoundError` when `of_nid` is absent; `TopFileNotFoundError` when no predecessor yields a result.

### CpgNode

- **Responsibility**: reads the Joern node properties under typed names. Each accessor returns the first property found among the listed keys (`AbcNodeQuerier.get_property`).
- **Input and errors**: each accessor is a property with no input and raises no exception.

| Accessor | Behavior (keys tried) | Output |
|----------|-----------------------|--------|
| `id -> str` | none | the node identifier |
| `code -> str \| None` | `code` | value |
| `label -> str \| None` | `labels:label`, `labels` | value |
| `flags -> list[str]` | `flags:string_array`, `flags:string[]`, `flags` | value split on single spaces; `[]` when absent, `['']` for an empty cell |
| `line_num -> int \| None` | `lineno:int`, `lineno` | `int` when the text is all digits, else `None` |
| `children_num -> int \| None` | `childnum:int`, `childnum` | same conversion |
| `func_id -> int \| None` | `funcid:int`, `funcid` | same conversion |
| `class_name -> str \| None` | `classname` | value |
| `namespace -> str \| None` | `namespace` | value |
| `name -> str \| None` | `name` | value |
| `end_num -> int \| None` | `endlineno:int`, `endlineno` | same conversion |
| `comment -> str \| None` | `doccomment` | value |
| `type -> str \| None` | `type` | value |

### CpgEdge

- **Responsibility**: reads the Joern edge properties under typed names.
- **Input**: each accessor is a property with no input.

| Accessor | Behavior (keys tried) | Output | Errors |
|----------|-----------------------|--------|--------|
| `id -> EdgeId` | none | the edge identifier | none |
| `start -> int \| None` | `start`, `start:START_ID` | `int` when all digits, else `int(from_nid)` | `ValueError` for a non-numeric source |
| `end -> int \| None` | `end`, `end:END_ID` | same, with `to_nid` | `ValueError` for a non-numeric target |
| `type -> str \| None` | `type`, `type:TYPE` | value | none |
| `var -> str \| None` | `var` | value | none |

## Function Specifications

- **`load_cpg_graph(nodes: Path | str, edges: Path | str) -> CpgGraph`** (`cpg2py`) — Responsibility: loads a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) into a `CpgGraph`.
  - **Behavior:** runs the phpjoern CSV reader of `src/cpg2py/_loaders.py`, which `load_storage` also runs for a folder of format `PHPJOERN_CSV`, and wraps its storage. The reader reads the node CSV file, then the edge CSV file, into a new `Storage` under [model.md](model.md) Cross-Structure Contracts. The source, target and edge type columns, `start`, `end` and `type` or their `:str` forms, and the edge key column `key:int` follow that contract. It logs a warning to the `cpg2py` logger for a duplicate node, a duplicate edge and each edge endpoint it creates; the level of that logger decides whether the warning is shown.
  - **Input:** `nodes`, the node file; `edges`, the edge file.
  - **Output:** the `CpgGraph` over the new storage.
  - **Errors:** `OSError` when a file cannot be read; `ValueError` for a `key:int` cell that is not an integer.
- **`save_tsv(storage: Storage, node_csv: Path | str, edge_csv: Path | str) -> None`** (`cpg2py`) — Responsibility: writes a storage as a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) that `load_cpg_graph` reads back.
  - **Behavior:** first checks every node and edge and collects the header of each file, then writes the node file and the edge file under [model.md](model.md) Cross-Structure Contracts "Storage → phpjoern CSV pair". Each pass reads every node and edge once.
  - **Input:** `storage`, the graph, which `save_tsv` leaves unchanged; `node_csv`, the node file; `edge_csv`, the edge file. Existing files are replaced.
  - **Output:** none.
  - **Errors:** `ValueError` for an identifier property that differs from its identifier and `TypeError` for a value that is not JSON-serializable, both before a file is opened; `OSError` when a file cannot be written.
- **`get_logger(name: str | None = None) -> logging.Logger`** (`cpg2py._logger`) — Responsibility: gives the package logger.
  - **Behavior:** on first call configures the logger `cpg2py` at level `WARNING` with one `stderr` handler formatting `%(asctime)s - %(name)s - %(levelname)s - %(message)s`.
  - **Input:** `name`, the name of a child logger, or `None`.
  - **Output:** the logger `cpg2py`, or its child `name`.
- **`set_log_level(level: int) -> None`** (`cpg2py._logger`) — Responsibility: sets the logging level.
  - **Behavior:** sets the level of the `cpg2py` logger and of its handlers.
  - **Input:** `level`, a `logging` level.
  - **Output:** none.

## Exception / Error Types

- **`TopFileNotFoundError(node_id: str, message: str | None = None)`** — `topfile_node` reaches no top file node from `node_id`; attribute `node_id`; default message `Cannot find top file node from node '<node_id>'`.
- `NodeNotFoundError`, `EdgeNotFoundError`: [design-querier.md](design-querier.md).

## Caller Examples

```python
from pathlib import Path

from cpg2py import NodeNotFoundError, load_cpg_graph

graph = load_cpg_graph(Path("nodes.csv"), Path("rels.csv"))
var = graph.first_node(lambda n: n.type == "AST_VAR")
print([p.id for p in graph.parent(var)], graph.topfile_node(var.id).name)
print([e.edge_id for e in graph.edges(lambda e: e.edge_type == "FLOWS_TO")])
try:
    graph.node("99")
except NodeNotFoundError as error:
    print(error.node_id)
```

## Open Gaps

- Should the traversals of `CpgGraph` and `CpgEdge.type` fall back to `edge_type` when an edge has no `type` property? Edges built through `Storage.add_edge` alone are never followed.
