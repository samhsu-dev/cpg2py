# CPG Querier Design

The [graph querier](glossary-graph.md#graph-querier) for a [code property graph (CPG)](glossary-graph.md#code-property-graph-cpg) exported by Joern, and its CSV loader. Base classes: [design-querier.md](design-querier.md); storage: [design-storage.md](design-storage.md); CSV-to-storage mapping: [model.md](model.md) Cross-Structure Contracts.

## Design Overview

- **Classes**: `CpgGraph`, `CpgNode`, `CpgEdge`
- **Relationships**: `CpgGraph` extends `AbcGraphQuerier[CpgNode, CpgEdge]`; `CpgNode` extends `AbcNodeQuerier`; `CpgEdge` extends `AbcEdgeQuerier`; `cpg_graph` creates a `Storage` and returns a `CpgGraph` over it.
- **Abstract**: none
- **Exceptions**: `TopFileNotFoundError` extends `CPGError`, raised by `CpgGraph.topfile_node`; `CpgGraph` raises `NodeNotFoundError` and `EdgeNotFoundError` (defined in [design-querier.md](design-querier.md)).
- **Dependency roles**: Orchestrator: `CpgGraph`. Data views: `CpgNode`, `CpgEdge`. Helpers: `cpg_graph`, `get_logger`, `set_log_level`.

## Class Specifications

### CpgGraph

- **Responsibility**: queries a CPG through `CpgNode` and `CpgEdge`, with traversals along [CPG edge types](glossary-graph.md#cpg-edge-type).
- **State**: the storage; `maxdepth` fixed at `-1` (no depth limit).
- **`EdgeCondition = Callable[[CpgEdge], bool]`** (class attribute) — the [edge condition](glossary-graph.md#edge-condition) type of its methods.
- **`__init__(target: Storage) -> None`** — wraps the storage.
- **`node(whose_id_is: str) -> CpgNode`** — never returns `None`; raises `NodeNotFoundError` when the node is absent. Any other exception during creation is logged and re-raised as `NodeNotFoundError`.
- **`edge(fid: str, tid: str, eid: str) -> CpgEdge`** — never returns `None`; raises `EdgeNotFoundError` when the edge is absent, with the same wrapping.
- **`succ(of: CpgNode, who_satisifies: EdgeCondition = ...) -> Iterable[CpgNode]`** and **`prev(...)`** — the base traversals, typed for `CpgEdge` conditions.
- **`children(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`** — `succ` over edges with `CpgEdge.type == "PARENT_OF"` that `extra` accepts.
- **`parent(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`** — `prev` over the same edges.
- **`flow_to(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`** — `succ` over edges with `CpgEdge.type == "FLOWS_TO"` that `extra` accepts.
- **`flow_from(of: CpgNode, extra: EdgeCondition = ...) -> Iterable[CpgNode]`** — `prev` over the same edges.
- **`topfile_node(of_nid: str) -> CpgNode`** — the [top file node](glossary-graph.md#top-file-node) of `of_nid`: returns the node itself when its `type` is `File` or its `flags` contain `TOPLEVEL_FILE`; otherwise calls itself on each predecessor over edges with `CpgEdge.type` in `PARENT_OF`, `ENTRY`, `EXIT`, in incidence order, and returns the first result. Raises `NodeNotFoundError` when `of_nid` is absent and `TopFileNotFoundError` when no predecessor yields a result; the failure is logged at level `ERROR`.
- **`topfile_node` cache**: `functools.lru_cache` (128 entries) keys results by graph and `of_nid`; the cache survives storage changes and keeps each graph alive until `CpgGraph.topfile_node.cache_clear()`.

The traversals above filter on `CpgEdge.type`, the edge's `type` property, not on `edge_type`. An edge without a `type` or `type:TYPE` property is never followed by them; `cpg_graph` sets the property from the `type` column.

### CpgNode

- **Responsibility**: reads the Joern node properties under typed names. Each accessor returns the first property found among the listed keys (`AbcNodeQuerier.get_property`).

| Accessor | Keys tried | Result |
|----------|------------|--------|
| `id -> str` | — | the node identifier |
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

| Accessor | Keys tried | Result |
|----------|------------|--------|
| `id -> tuple[str, str, str]` | — | the edge identifier |
| `start -> int \| None` | `start`, `start:START_ID` | `int` when all digits, else `int(from_nid)`, which raises `ValueError` for a non-numeric source |
| `end -> int \| None` | `end`, `end:END_ID` | same, with `to_nid` |
| `type -> str \| None` | `type`, `type:TYPE` | value |
| `var -> str \| None` | `var` | value |

## Function Specifications

- **`cpg_graph(node_csv: Path, edge_csv: Path, verbose: bool = False) -> CpgGraph`** (`cpg2py`) — reads the node CSV file, then the edge CSV file, into a new `Storage` under [model.md](model.md) Cross-Structure Contracts, and returns `CpgGraph` over it. The edge identifier comes from the columns `start`, `end` and `type`. With `verbose`, it logs a warning for a duplicate node, a duplicate edge and each edge endpoint it creates. Raises `OSError` when a file cannot be read.
- **`get_logger(name: str | None = None) -> logging.Logger`** (`cpg2py._logger`) — on first call configures the logger `cpg2py` at level `WARNING` with one `stderr` handler formatting `%(asctime)s - %(name)s - %(levelname)s - %(message)s`; returns that logger, or its child `name`.
- **`set_log_level(level: int) -> None`** (`cpg2py._logger`) — sets the level of the `cpg2py` logger and of its handlers.

## Exception / Error Types

- **`TopFileNotFoundError(node_id: str, message: str | None = None)`** — `topfile_node` reaches no top file node from `node_id`; attribute `node_id`; default message `Cannot find top file node from node '<node_id>'`.
- `NodeNotFoundError`, `EdgeNotFoundError`: [design-querier.md](design-querier.md).

## Caller Examples

```python
from pathlib import Path

from cpg2py import NodeNotFoundError, cpg_graph

graph = cpg_graph(Path("nodes.csv"), Path("rels.csv"))
var = graph.first_node(lambda n: n.type == "AST_VAR")
print([p.id for p in graph.parent(var)], graph.topfile_node(var.id).name)
print([e.edge_id for e in graph.edges(lambda e: e.edge_type == "FLOWS_TO")])
try:
    graph.node("99")
except NodeNotFoundError as error:
    print(error.node_id)
```

## Open Gaps

- Should `cpg_graph` accept the edge CSV headers `start:str`, `end:str` and `type:str`? It reads only `start`, `end` and `type`; a file with the suffixed headers loads every row as the edge `("None", "None", "None")`.
- Should the traversals of `CpgGraph` and `CpgEdge.type` fall back to `edge_type` when an edge has no `type` property? Edges built through `Storage.add_edge` alone are never followed.
