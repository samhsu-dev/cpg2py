# cpg2py

[![PyPI](https://img.shields.io/pypi/v/cpg2py)](https://pypi.org/project/cpg2py/)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fsamhsu-dev%2Fcpg2py%2Fmain%2Fpyproject.toml)](pyproject.toml)
[![License](https://img.shields.io/github/license/samhsu-dev/cpg2py)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/samhsu-dev/cpg2py)](https://github.com/samhsu-dev/cpg2py)
[![Repo size](https://img.shields.io/github/repo-size/samhsu-dev/cpg2py)](https://github.com/samhsu-dev/cpg2py)

> **cpg2py**: [code property graph](docs/glossary-graph.md#code-property-graph-cpg) (CPG) to Python.

Load [Joern](https://joern.io/) CPG files into Python, query and change them, and save them back for Joern.

## Install

Prerequisites: Python 3.11 or later, and either [uv](https://docs.astral.sh/uv/) or pip.

Install with uv:

```bash
uv add cpg2py
```

Install with pip:

```bash
pip install cpg2py
```

## Usage

`load_joern_graph` reads a Joern `cpg.bin` ([flatgraph file](docs/glossary-formats.md#flatgraph-file) or [OverflowDB file](docs/glossary-formats.md#overflowdb-file)) or a `joern-export` folder. This example reads the CPG of [tests/data/tiny-src](tests/data/tiny-src):

```python
from cpg2py import load_joern_graph

graph = load_joern_graph("cpg.bin")
greet = next(c for c in graph.calls() if c.name == "greet")
print(greet.code, [m.full_name for m in graph.callees(greet)])
run = next(m for m in graph.methods() if m.full_name == "run")
graph.add_call_edge(greet, run)
graph.save("cpg.bin")
```

```text
greet($input) ['greet']
```

`load_cpg_graph` reads a [phpjoern CSV pair](docs/glossary-formats.md#phpjoern-csv-pair), here `nodes.csv` and `rels.csv`. The edge file names its columns `start`, `end`, `type`, or `start:str`, `end:str`, `type:str`:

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
from cpg2py import load_cpg_graph

graph = load_cpg_graph("nodes.csv", "rels.csv")
func = graph.node("2")
print(func.name, func.line_number)
print([child.name for child in graph.children(func)])
print([node.node_id for node in graph.flows_to(graph.node("3"))])
print(graph.top_file_node(graph.node("3")).name)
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
| `load_joern_graph` | `load_joern_graph(path: Path \| str, graph_format: GraphFormat \| str \| None = None, *, schema: JoernSchema \| None = None) -> JoernGraph` — loads any Joern graph file format |
| `load_storage` | `load_storage(path: Path \| str, graph_format: GraphFormat \| str \| None = None, *, schema: JoernSchema \| None = None) -> Storage` — reads any graph file format, detected when `graph_format` is `None` |
| `save_flatgraph` | `save_flatgraph(storage: Storage, path: Path \| str, *, schema: JoernSchema \| None = None) -> dict[str, str]` — writes a flatgraph file that Joern 4 loads; returns the changed node identifiers |
| `JoernGraph` | `JoernGraph(storage: Storage, *, schema: JoernSchema \| None = None)` — `schema`, `nodes_by_label`, `calls`, `methods`, `callees`, `callers`, `add_call_edge`, `save`, and the queries of `GraphQuerier` |
| `JoernNode` | node view — `label`, `name`, `full_name`, `method_full_name`, `signature`, `code`, `filename`, `line_number`, and the members of `NodeQuerier` |
| `JoernEdge` | edge view — `variable`, and the members of `EdgeQuerier` |
| `GraphFormat`, `JoernSchema` | graph file format enum; the Joern schema, `JoernSchema.bundled()` for Joern 4.0.655 |
| `PropertySpec`, `PropertyType`, `PropertyQuantity` | the property type and property quantity `JoernSchema.property` gives for one property of a node label |
| `load_cpg_graph` | `load_cpg_graph(nodes: Path \| str, edges: Path \| str) -> CpgGraph` — loads a phpjoern CSV pair |
| `save_tsv` | `save_tsv(storage: Storage, nodes: Path \| str, edges: Path \| str) -> None` — writes a phpjoern CSV pair |
| `save_json` | `save_json(storage: Storage, path: Path \| str) -> None` — writes a JSON file that `load_storage` reads back |
| `get_logger`, `set_log_level` | `get_logger(name: str \| None = None) -> logging.Logger` — the logger `cpg2py` or a child of it, to which the package attaches only a `logging.NullHandler`; `set_log_level(level: int) -> None` — sets its level |
| `CpgGraph` | `CpgGraph(storage: Storage)` — `node`, `edge`, `nodes`, `first_node`, `edges`, `successors`, `predecessors`, `children`, `parents`, `flows_to`, `flows_from`, `descendants`, `ancestors`, `top_file_node` |
| `CpgNode` | node view — `code`, `label`, `flags`, `line_number`, `child_index`, `func_id`, `class_name`, `namespace`, `name`, `end_line_number`, `comment`, `type`, and the members of `NodeQuerier` |
| `CpgEdge` | edge view — `start`, `end`, `type`, `variable`, and the members of `EdgeQuerier` |
| `Storage` | `Storage()` — in-memory directed multigraph with node and edge properties |
| `GraphQuerier`, `NodeQuerier`, `EdgeQuerier` | base classes of the `Cpg` and `Joern` classes above, and of queriers for other graph schemas |
| `NodeQuerier` members | `node_id`, `properties`, `get_property`, `first_property`, `set_property`, `set_properties` |
| `EdgeQuerier` members | `edge_id`, `source_id`, `target_id`, `edge_type`, `edge_key`, `properties`, `get_property`, `first_property`, `set_property`, `set_properties` |
| `CpgError` | base exception; `NodeNotFoundError`, `EdgeNotFoundError`, `TopFileNotFoundError`, `FormatError`, `SchemaError` extend it; `FormatError`, raised for a file that breaks the layout of its graph file format, is also a `ValueError` |

Full API: [docs/design-joern.md](docs/design-joern.md), [docs/design-formats.md](docs/design-formats.md), [docs/design-cpg.md](docs/design-cpg.md), [docs/design-storage.md](docs/design-storage.md), [docs/design-querier.md](docs/design-querier.md).

## Citation

cpg2py is derived from a subproject of [CoBrA](https://doi.org/10.1145/3744916.3773195). It requests that every project using the library cite the CoBrA paper.

```bibtex
@inproceedings{xu2026cobra,
  title     = {CoBrA: Context-, Branch-sensitive Static Analysis for Detecting Taint-style Vulnerabilities in PHP Web Applications},
  author    = {Xu, Yichao and Kang, Mingqing and Thimmaiah, Neil and Gjomemo, Rigel and Venkatakrishnan, V. N. and Cao, Yinzhi},
  booktitle = {Proceedings of the 48th IEEE/ACM International Conference on Software Engineering (ICSE)},
  year      = {2026},
  address   = {Rio de Janeiro, Brazil},
  doi       = {10.1145/3744916.3773195}
}
```

## Contributing

Development setup and checks: [docs/impl.md](docs/impl.md).

## Documentation

- [docs/concept.md](docs/concept.md) — problem, scope, core concepts and usage scenarios.
- [docs/model.md](docs/model.md) — graph invariants and the mapping between each graph file format and a storage.
- [docs/design-formats.md](docs/design-formats.md) — format detection, the readers, the Joern schema, the flatgraph writer and the JSON writer.
- [docs/design-joern.md](docs/design-joern.md) — `JoernGraph`, `JoernNode`, `JoernEdge` and `load_joern_graph`.
- [docs/design-storage.md](docs/design-storage.md) — `Storage`, its base layer and its delta layer.
- [docs/design-querier.md](docs/design-querier.md) — querier base classes, traversal semantics and exceptions.
- [docs/design-cpg.md](docs/design-cpg.md) — `CpgGraph`, `CpgNode`, `CpgEdge`, `load_cpg_graph` and `save_tsv`.

## For Agents

Agent-consumable documentation index at [`docs/llms.txt`](docs/llms.txt) (llmstxt.org format).

## License

GPL-2.0-only — see [LICENSE](LICENSE).
