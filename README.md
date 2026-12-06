# cpg2py

[![PyPI](https://img.shields.io/pypi/v/cpg2py)](https://pypi.org/project/cpg2py/)
[![Python](https://img.shields.io/pypi/pyversions/cpg2py)](https://pypi.org/project/cpg2py/)
[![License](https://img.shields.io/github/license/samhsu-dev/cpg2py)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/samhsu-dev/cpg2py)](https://github.com/samhsu-dev/cpg2py)
[![Repo size](https://img.shields.io/github/repo-size/samhsu-dev/cpg2py)](https://github.com/samhsu-dev/cpg2py)

> **cpg2py**: [code property graph](docs/glossary-graph.md#code-property-graph-cpg) (CPG) to Python.

Load [Joern](https://joern.io/) code property graph CSV exports into Python and query nodes, edges and traversals.

## Install

Prerequisites: Python 3.8 or later, and either [uv](https://docs.astral.sh/uv/) or pip.

```bash
uv add cpg2py
pip install cpg2py
```

## Usage

Tab-separated Joern export, `nodes.csv` and `rels.csv`. The edge file names its columns `start`, `end`, `type`, or `start:str`, `end:str`, `type:str`:

```text
id:int	name	type	flags:string_array	lineno:int
1	f.php	File	TOPLEVEL_FILE	1
2	main	AST_FUNC_DECL		3
3	x	AST_VAR		4
```

```text
start	end	type	var
1	2	PARENT_OF	
2	3	PARENT_OF	
3	2	FLOWS_TO	x
```

```python
from pathlib import Path

from cpg2py import cpg_graph

graph = cpg_graph(Path("nodes.csv"), Path("rels.csv"))
func = graph.node("2")
print(func.name, func.line_num)
print([child.name for child in graph.children(func)])
print([node.id for node in graph.flow_to(graph.node("3"))])
print(graph.topfile_node("3").name)
```

```text
main 3
['x']
['2']
f.php
```

## API

All names are imported from `cpg2py`.

| Name | Signature or role |
|------|-------------------|
| `cpg_graph` | `cpg_graph(node_csv: Path, edge_csv: Path, verbose: bool = False) -> CpgGraph` — loads a Joern CSV export |
| `storage_from_json` | `storage_from_json(path: Path \| str) -> Storage` — loads a graph saved by `Storage.save_json` |
| `CpgGraph` | `CpgGraph(target: Storage)` — `node`, `edge`, `nodes`, `first_node`, `edges`, `succ`, `prev`, `children`, `parent`, `flow_to`, `flow_from`, `descendants`, `ancestors`, `topfile_node` |
| `CpgNode` | node view — `id`, `code`, `label`, `flags`, `line_num`, `children_num`, `func_id`, `class_name`, `namespace`, `name`, `end_num`, `comment`, `type` |
| `CpgEdge` | edge view — `id`, `start`, `end`, `type`, `var`, `from_nid`, `to_nid`, `edge_type` |
| `Storage` | `Storage()` — in-memory directed multigraph with node and edge properties; `save_json`, `load_json` |
| `AbcGraphQuerier`, `AbcNodeQuerier`, `AbcEdgeQuerier` | base classes for queriers of other graph schemas |
| `CPGError` | base exception; `NodeNotFoundError`, `EdgeNotFoundError`, `TopFileNotFoundError` extend it |

Full API: [docs/design-cpg.md](docs/design-cpg.md), [docs/design-storage.md](docs/design-storage.md), [docs/design-querier.md](docs/design-querier.md).

## Contributing

Development setup and checks: [docs/impl.md](docs/impl.md).

## Documentation

- [docs/concept.md](docs/concept.md) — problem, scope, core concepts and usage scenarios.
- [docs/model.md](docs/model.md) — graph invariants and the CSV and JSON file mappings.
- [docs/design-storage.md](docs/design-storage.md) — `Storage` and JSON persistence.
- [docs/design-querier.md](docs/design-querier.md) — querier base classes, traversal semantics and exceptions.
- [docs/design-cpg.md](docs/design-cpg.md) — `CpgGraph`, `CpgNode`, `CpgEdge` and the CSV loader.

## For Agents

Agent-consumable documentation index at [`docs/llms.txt`](docs/llms.txt) (llmstxt.org format).

## License

[MIT](LICENSE)
