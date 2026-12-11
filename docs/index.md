# cpg2py — query Joern code property graphs from Python

| File | Content |
|------|---------|
| concept.md | Problem, scope, core concepts, module contracts and scenarios |
| model.md | Entities, relations, invariants, graph file format and JSON mappings to storage |
| design-storage.md | `Storage` with base and delta layers |
| design-storage-base-layer.md | `GraphBase` and `GraphBuilder` of the base layer |
| design-formats.md | `GraphFormat`, `detect_format`, the readers, `JoernSchema`, `FlatgraphWriter`, `load_storage`, `save_json`, `save_flatgraph` |
| design-querier.md | Generic graph, node and edge querier base classes and exceptions |
| design-cpg.md | `CpgGraph`, `CpgNode`, `CpgEdge`, `load_cpg_graph`, `save_tsv`, logging |
| design-joern.md | `JoernGraph`, `JoernNode`, `JoernEdge`, `load_joern_graph` |
| impl.md | Library APIs, file format findings, build tools, developer commands |
| glossary.md | Glossary routing file |
| glossary-graph.md | Glossary entries for graph, storage, querier and CPG edge terms |
| glossary-formats.md | Glossary entries for graph file formats and Joern terms |
| glossary-retired.md | Retired glossary names |
| llms.txt | Agent-consumable documentation index |
