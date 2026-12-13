# CPG Querier Design

The [graph querier](glossary-graph.md#graph-querier) for a [code property graph (CPG)](glossary-graph.md#code-property-graph-cpg) exported by phpjoern, its CSV loader and its TSV writer. Base classes: [design-querier.md](design-querier.md); storage: [design-storage.md](design-storage.md); mapping from a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) to a storage: [model.md](model.md) Cross-Structure Contracts.

## Design Overview

- **Classes**: `CpgGraph`, `CpgNode`, `CpgEdge`
- **Relationships**: `CpgGraph` extends `GraphQuerier[CpgNode, CpgEdge]`; `CpgNode` extends `NodeQuerier`; `CpgEdge` extends `EdgeQuerier`; `load_cpg_graph` creates a `Storage` and returns a `CpgGraph` over it; `save_tsv` writes a `Storage` in the layout `load_cpg_graph` reads.
- **Abstract**: none
- **Exceptions**: `TopFileNotFoundError` extends `CpgError`, raised by `CpgGraph.top_file_node`. Methods of `CpgGraph` that take a node querier raise `ValueError` for one from another storage. `load_cpg_graph` raises `FormatError` ([design-formats.md](design-formats.md)); `CpgGraph` raises `NodeNotFoundError` and `EdgeNotFoundError` (defined in [design-querier.md](design-querier.md)).
- **Dependency roles**: Orchestrator: `CpgGraph`. Data views: `CpgNode`, `CpgEdge`. Helpers: `load_cpg_graph`, `save_tsv`, `get_logger`, `set_log_level`.

## Class / Type Specifications

### CpgGraph

- **Responsibility**: queries a CPG through `CpgNode` and `CpgEdge`, with traversals along [CPG edge types](glossary-graph.md#cpg-edge-type).
- **State**: the storage, in the attribute `_storage` of `GraphQuerier`; every name of `CpgGraph`, `CpgNode` and `CpgEdge` that starts with one underscore belongs to the class, state and methods alike, and a subclass must not assign or define it. These names are those of their base classes ([design-querier.md](design-querier.md), State) and the method `_integer` of `CpgNode`.
- **Class attributes**: `EdgeCondition = Callable[[CpgEdge], bool]`, the [edge condition](glossary-graph.md#edge-condition) type of its methods.
- **Inherited**: `nodes`, `first_node`, `edges`, `successors`, `predecessors`, `descendants` and `ancestors` of `GraphQuerier` ([design-querier.md](design-querier.md)), which return `CpgNode` and `CpgEdge`.
- **Edge type test**: `children`, `parents`, `flows_to`, `flows_from` and `top_file_node` follow an edge by its [edge type](glossary-graph.md#edge-type), `edge_type` of the edge identifier, whatever its properties hold; an edge added through `Storage.add_edge` alone is followed. `load_cpg_graph` takes the edge type from the `type` column, or from `type:str` when the header row lacks `type`. `CpgEdge.type` reads the `type` property and takes no part in the test. The four relation methods ask `where` only about edges of their edge type.
- **Errors**: `children`, `parents`, `flows_to` and `flows_from` apply the [storage test](design-querier.md#nodequerier) at the call and raise `ValueError` for a node querier of another storage. A method without a listed error raises no exception of its own.

Methods:

- **`__init__(storage: Storage) -> None`**
  - **Behavior:** wraps the storage.
  - **Input:** `storage`, the storage.
  - **Output:** none.
- **`node(node_id: str) -> CpgNode`**
  - **Behavior:** creates the `CpgNode`.
  - **Input:** `node_id`, the node identifier.
  - **Output:** the `CpgNode`.
  - **Errors:** `NodeNotFoundError` when the node is absent.
- **`edge(source: str, target: str, edge_type: str, key: int = 0) -> CpgEdge`**
  - **Behavior:** creates the `CpgEdge`.
  - **Input:** `source`, `target`, the source and target node identifiers; `edge_type`, the edge type; `key`, the [edge key](glossary-graph.md#edge-key).
  - **Output:** the `CpgEdge`.
  - **Errors:** `EdgeNotFoundError` when the edge is absent; `ValueError` when the edge key check of [design-storage.md](design-storage.md) refuses `key`.
- **`children(node: CpgNode, where: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `successors` over the edges of edge type `PARENT_OF` that `where` accepts.
  - **Input:** `node`, the parent node; `where`, an additional edge condition.
  - **Output:** the child nodes.
- **`parents(node: CpgNode, where: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `predecessors` over the same edges.
  - **Input:** `node`, the child node; `where`, an additional edge condition.
  - **Output:** the parent nodes.
- **`flows_to(node: CpgNode, where: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `successors` over the edges of edge type `FLOWS_TO` that `where` accepts.
  - **Input:** `node`, the node a value flows from; `where`, an additional edge condition.
  - **Output:** the nodes the value flows to.
- **`flows_from(node: CpgNode, where: EdgeCondition = ...) -> Iterable[CpgNode]`**
  - **Behavior:** `predecessors` over the same edges.
  - **Input:** `node`, the node a value flows to; `where`, an additional edge condition.
  - **Output:** the nodes the value flows from.
- **`top_file_node(node: CpgNode) -> CpgNode`**
  - **Behavior:** finds the [top file node](glossary-graph.md#top-file-node) of `node` by a depth-first search that reads the storage at each call and keeps no result between calls, so a call after a storage change gives the result of the changed storage. A node is the result when its `type` is `File` or its `flags` contain `TOPLEVEL_FILE`; otherwise the search continues with its predecessors over the edges of edge type `PARENT_OF`, `ENTRY` or `EXIT`, in the [storage order](glossary-graph.md#storage-order) of its incoming edges, and returns the first result. It visits each node once, so it ends on a cycle. It writes no log record; a failed search is reported by the exception alone.
  - **Input:** `node`, the node to start from, a node querier of the storage of this graph querier. The search reads only its node identifier, as the traversal methods do, so a node querier of another class on the same storage gives the same result.
  - **Output:** the top file node.
  - **Errors:** `ValueError` when `node` is a node querier of another storage (the storage test of [design-querier.md](design-querier.md)), tested at the call before the search; `NodeNotFoundError` when `node` is not in the storage; `TopFileNotFoundError` when the search reaches no top file node.

### CpgNode

- **Responsibility**: reads the node properties of a phpjoern CSV pair under typed names. Each accessor returns the first property found among the listed keys (`NodeQuerier.first_property`).
- **Input and errors**: each accessor is a property with no input and raises `NodeNotFoundError` once the node is removed.

| Accessor | Behavior (keys tried) | Output |
|----------|-----------------------|--------|
| `code -> str \| None` | `code` | value |
| `label -> str \| None` | `labels:label`, `labels` | the text of the phpjoern `labels` column; it is not the [node label](glossary-graph.md#node-label), which is the property `label` of a node read from a Joern graph file format |
| `flags -> list[str]` | `flags:string_array`, `flags:string[]`, `flags` | value split on single spaces; `[]` when absent, `['']` for an empty cell |
| `line_number -> int \| None` | `lineno:int`, `lineno` | `int` for one or more ASCII decimal digits, so that `"12"` gives `12` and `"٣"`, `"²"`, `"-1"` and `""` give `None` |
| `child_index -> int \| None` | `childnum:int`, `childnum` | the [child index](glossary-graph.md#child-index), same conversion |
| `func_id -> int \| None` | `funcid:int`, `funcid` | same conversion |
| `class_name -> str \| None` | `classname` | value |
| `namespace -> str \| None` | `namespace` | value |
| `name -> str \| None` | `name` | value |
| `end_line_number -> int \| None` | `endlineno:int`, `endlineno` | same conversion |
| `comment -> str \| None` | `doccomment` | value |
| `type -> str \| None` | `type` | value |

### CpgEdge

- **Responsibility**: reads the edge properties of a phpjoern CSV pair under typed names.
- **Input and errors**: each accessor is a property with no input and raises `EdgeNotFoundError` once the edge is removed.

| Accessor | Behavior (keys tried) | Output |
|----------|-----------------------|--------|
| `start -> int \| None` | `start`, `start:START_ID` | Try the property text, then `source_id`. Return the first that consists of one or more ASCII decimal digits as an `int`, or `None` if neither qualifies. |
| `end -> int \| None` | `end`, `end:END_ID` | same, with `target_id` |
| `type -> str \| None` | `type`, `type:TYPE` | value |
| `variable -> str \| None` | `var` | value |

## Function Specifications

- **`load_cpg_graph(nodes: Path | str, edges: Path | str) -> CpgGraph`** (`cpg2py`) — Responsibility: loads a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) into a `CpgGraph`.
  - **Behavior:** runs the phpjoern CSV reader of `src/cpg2py/_phpjoern_csv.py`, which `load_storage` also runs for a folder of format `PHPJOERN_CSV`, and wraps its storage. `load_cpg_graph` and `save_tsv` take the node file and the edge file as two paths, under any file names; `load_storage` takes one folder and reads its files `nodes.csv` and `rels.csv`. The reader reads the node CSV file, then the edge CSV file, into a new `Storage` under [model.md](model.md) Cross-Structure Contracts. The source, target and edge type columns, `start`, `end` and `type` or their `:str` forms, and the edge key column `key:int` follow that contract. After it has read a file, the reader logs at most one record of level `WARNING` for that file to the `cpg2py` logger, and none for a file without such rows. The record of the node file is `<path>: rows that repeat a node identifier: <count> (first: '<node identifier>')`. The record of the edge file holds, joined by `; `, each of the two parts whose count is above 0: `rows that repeat an edge: <count> (first: <edge identifier>)` and `nodes created for a source or target without a node row: <count> (first: '<node identifier>')`. A file that raises `FormatError` logs no record.
  - **Input:** `nodes`, the node file; `edges`, the edge file.
  - **Output:** the `CpgGraph` over the new storage.
  - **Errors:** `OSError` when a file cannot be read. `FormatError` ([design-formats.md](design-formats.md)), which names the file and the row, when a file is not UTF-8 text or the CSV parser refuses it; when a file has no header row, the node file names neither `id:int` nor `id`, or the edge file lacks the source, target or edge type column in both of its forms; when a row holds fewer or more cells than its header row, the selected node identifier, source or target cell is empty, or a non-empty `key:int` cell contains anything but ASCII decimal digits.
- **`save_tsv(storage: Storage, nodes: Path | str, edges: Path | str) -> None`** (`cpg2py`) — Responsibility: writes a storage as a [phpjoern CSV pair](glossary-formats.md#phpjoern-csv-pair) that `load_cpg_graph` reads back.
  - **Behavior:** first checks every node and edge and collects the header of each file, then writes the node file and the edge file under [model.md](model.md) Cross-Structure Contracts "Storage → phpjoern CSV pair", with the nodes in `Storage.nodes` order and the edges in `Storage.edges` order. A cell holds a `str` value as is, the `str()` text of an `int`, `float` or `bool` value, the `json.dumps` text of any other value, and nothing for `None`. Each pass reads every node and edge once.
  - **Input:** `storage`, the graph, which `save_tsv` leaves unchanged; `nodes`, the node file; `edges`, the edge file. Existing files are replaced.
  - **Output:** none.
  - **Errors:** `ValueError` for an empty node identifier or an identifier property that differs from its identifier and `TypeError` for a value that is not JSON-serializable, both before a file is opened; `OSError` when a file cannot be written.
- **`get_logger(name: str | None = None) -> logging.Logger`** (`cpg2py`) — Responsibility: gives the logger of the package.
  - **Behavior:** returns the logger `cpg2py` of the standard `logging` module, or one of its child loggers. Importing `cpg2py` attaches one `logging.NullHandler` to that logger and nothing else: the package sets no level, no formatter and no handler that writes, so a record reaches the handlers the caller configures on the logger `cpg2py` or on the root logger, and a program that configures no logging shows none. The phpjoern CSV reader is the only code of the package that logs.
  - **Input:** `name`, the name of a child logger, or `None` or `""` for the logger `cpg2py`.
  - **Output:** the logger `cpg2py`, or its child `cpg2py.<name>`; the same object at each call.
- **`set_log_level(level: int) -> None`** (`cpg2py`) — Responsibility: sets the level of the logger of the package.
  - **Behavior:** calls `setLevel(level)` on the logger `cpg2py` and leaves every handler unchanged. The package never calls it.
  - **Input:** `level`, a `logging` level, such as `logging.ERROR`.
  - **Output:** none.

## Exception / Error Types

- **`TopFileNotFoundError(node_id: str)`** — `top_file_node` reaches no top file node from `node_id`; attribute `node_id`; message `Cannot find top file node from node '<node_id>'`.
- `NodeNotFoundError`, `EdgeNotFoundError`: [design-querier.md](design-querier.md).

## Caller Examples

```python
from pathlib import Path

from cpg2py import NodeNotFoundError, load_cpg_graph

graph = load_cpg_graph(Path("nodes.csv"), Path("rels.csv"))
var = graph.first_node(lambda n: n.type == "AST_VAR")
print([p.node_id for p in graph.parents(var)], graph.top_file_node(var).name)
print([e.edge_id for e in graph.edges(lambda e: e.edge_type == "FLOWS_TO")])
try:
    graph.node("99")
except NodeNotFoundError as error:
    print(error.node_id)
```

## Open Gaps

- What does `save_tsv` do with an `int` property value or an edge key of more decimal digits than `sys.get_int_max_str_digits()`, 4300 by default? It takes the cell text from `str()`, which refuses such an `int`, so `save_tsv` raises `ValueError` before a file is opened, where `save_json` raises `TypeError` for the same storage; no sentence states the result.
