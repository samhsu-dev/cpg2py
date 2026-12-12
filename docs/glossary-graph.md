# Glossary: Graph and Queries

Routing file: [glossary.md](glossary.md).

## Code property graph

### Code property graph (CPG)
- **Definition:** A directed multigraph whose nodes are code elements and whose typed edges combine abstract syntax tree, control flow and data flow relations between them.
- **Example:** a Joern export with node rows `1 File`, `2 AST_FUNC_DECL` and the edge row `1 2 PARENT_OF` → a CPG of two nodes joined by one `PARENT_OF` edge.
- **Source:** `src/cpg2py/_cpg/graph.py` `CpgGraph`; `src/cpg2py/_loaders.py` `load_cpg_graph`

## Storage

### Storage
- **Definition:** An in-memory directed multigraph that keeps a property dictionary for each node and each edge.
- **Source:** `src/cpg2py/_abc/storage.py` `Storage`

### Base layer
- **Definition:** The immutable part of a storage that a reader fills once from a graph file, kept in columns per property and in compressed sparse row arrays per edge direction.
- **Example:** `load_storage("cpg.bin")` → a storage whose base layer holds every node and edge of the file.
- **Source:** `src/cpg2py/_abc/base.py` `GraphBase`; `src/cpg2py/_abc/base.py` `GraphBuilder`

### Delta layer
- **Definition:** The part of a storage that records every change after creation: added nodes and edges, removed nodes and edges, and changed properties; a storage reads as the merge of its optional base layer and its delta layer.
- **Example:** `storage.add_edge("1", "2", "CALL")` on a storage read from a file → the delta layer holds that one edge; the base layer is unchanged.
- **Source:** `src/cpg2py/_abc/storage.py` `Storage`

### Property
- **Definition:** A key-value pair with a string key, attached to one node or one edge of a storage.
- **Example:** node CSV row `2	main	AST_FUNC_DECL` under header `id:int	name	type` → property `name` with value `"main"` on node `"2"`.
- **Source:** `src/cpg2py/_abc/storage.py` `set_node_property`; `src/cpg2py/_abc/storage.py` `set_edge_property`

### Node identifier
- **Definition:** The string that names one node of a storage.
- **Example:** node CSV row `1	f.php	File` under header `id:int	name	type` → `"1"`.
- **Source:** `src/cpg2py/_abc/storage.py` `add_node`; `src/cpg2py/_abc/node.py` `node_id`

### Source
- **Definition:** The node at which a directed edge starts.
- **Example:** edge CSV row `1	2	PARENT_OF` under header `start	end	type` → node `"1"`.
- **Source:** `src/cpg2py/_abc/storage.py` `add_edge`; `src/cpg2py/_abc/edge.py` `source_id`

### Target
- **Definition:** The node at which a directed edge ends.
- **Example:** edge CSV row `1	2	PARENT_OF` under header `start	end	type` → node `"2"`.
- **Source:** `src/cpg2py/_abc/storage.py` `add_edge`; `src/cpg2py/_abc/edge.py` `target_id`

### Edge type
- **Definition:** The string label that names the relation one edge stands for.
- **Example:** edge CSV row `1	2	PARENT_OF` under header `start	end	type` → `"PARENT_OF"`.
- **Source:** `src/cpg2py/_abc/edge.py` `edge_type`

### Parallel edge
- **Definition:** An edge that has the same source, target and edge type as another edge of its storage.
- **Example:** two `REACHING_DEF` edges from node `"5"` to node `"9"` with variables `$a` and `$b` → each is a parallel edge of the other.
- **Source:** `src/cpg2py/_abc/storage.py` `add_edge`

### Edge key
- **Definition:** The non-negative integer that tells apart the edges with the same source, target and edge type in one storage; an edge added without an edge key takes the smallest one that none of them holds.
- **Example:** two `REACHING_DEF` edges from node `"5"` to node `"9"` with variables `$a` and `$b` → edge keys `0` and `1`.
- **Source:** `src/cpg2py/_abc/storage.py` `add_edge`; `src/cpg2py/_abc/edge.py` `edge_key`

### Edge identifier
- **Definition:** The 4-tuple of source node identifier, target node identifier, edge type and edge key that names one edge of a storage; a triple names the edge with edge key `0`.
- **Example:** edge CSV row `1	2	PARENT_OF` under header `start	end	type` → `("1", "2", "PARENT_OF", 0)`.
- **Source:** `src/cpg2py/_abc/storage.py` `EdgeId`; `src/cpg2py/_abc/edge.py` `edge_id`

### Node label
- **Definition:** The Joern node type of a node, stored as its property `label`.
- **Example:** flatgraph node of kind `CALL` → property `label` with value `"CALL"`.
- **Source:** `src/cpg2py/_joern/node.py` `label`

## Queriers

### Node querier
- **Definition:** An object bound to one node identifier of a storage that reads and writes the properties of that node and exists only for a node the storage holds at its creation.
- **Source:** `src/cpg2py/_abc/node.py` `NodeQuerier`; `src/cpg2py/_cpg/node.py` `CpgNode`

### Edge querier
- **Definition:** An object bound to one edge identifier of a storage that reads and writes the properties of that edge and exists only for an edge the storage holds at its creation.
- **Source:** `src/cpg2py/_abc/edge.py` `EdgeQuerier`; `src/cpg2py/_cpg/edge.py` `CpgEdge`

### Graph querier
- **Definition:** An object over one storage that creates node queriers and edge queriers and runs filters and traversals over them, generic over one node querier type and one edge querier type.
- **Source:** `src/cpg2py/_abc/graph.py` `GraphQuerier`; `src/cpg2py/_cpg/graph.py` `CpgGraph`

### Node condition
- **Definition:** A predicate over a node querier that selects the nodes a graph querier query yields.
- **Example:** `lambda n: n.type == "AST_VAR"` on the CPG above with node `3` of type `AST_VAR` → selects node `3`.
- **Source:** `src/cpg2py/_abc/graph.py` `NodeCondition`

### Edge condition
- **Definition:** A predicate over an edge querier that selects the edges a graph querier query yields or a traversal follows.
- **Example:** `lambda e: e.edge_type == "PARENT_OF"` → follows only `PARENT_OF` edges.
- **Source:** `src/cpg2py/_abc/graph.py` `EdgeCondition`; `src/cpg2py/_cpg/graph.py` `EdgeCondition`

## CPG queries

### Top file node
- **Definition:** For a given node, the first node reached by following `PARENT_OF`, `ENTRY` and `EXIT` edges from target to source, starting at the node itself, whose `type` property is `File` or whose `flags` include `TOPLEVEL_FILE`.
- **Example:** nodes `1` (type `File`), `2`, `3` with `PARENT_OF` edges `1→2` and `2→3` → the top file node of `3` is `1`.
- **Source:** `src/cpg2py/_cpg/graph.py` `top_file_node`

### Child index
- **Definition:** The position of a node among the child nodes of its abstract syntax tree parent, as the exporter numbers it, stored as the node property `childnum`.
- **Example:** node CSV row `3	x	AST_VAR	0` under header `id:int	name	type	childnum:int` → child index `0`.
- **Source:** `src/cpg2py/_cpg/node.py` `child_index`

### CPG graph querier
- **Is a:** Graph querier
- **Definition:** A graph querier over a code property graph whose node queriers and edge queriers read Joern properties under typed names and that adds child, parent and data flow queries and the top file node search.
- **Example:** `load_cpg_graph("nodes.csv", "rels.csv")` on the Joern export of the CPG example → a CPG graph querier whose `children(graph.node("1"))` yields node `2`.
- **Source:** `src/cpg2py/_cpg/graph.py` `CpgGraph`; `src/cpg2py/_loaders.py` `load_cpg_graph`

## CPG edge types

### CPG edge type
- **Is a:** Edge type
- **Definition:** An edge type that the CPG graph querier interprets by its name.
- **Source:** `src/cpg2py/_cpg/graph.py` `CpgGraph`

| Member | Definition | Reference | Literature | Tools |
|--------|------------|-----------|------------|-------|
| `PARENT_OF` | Abstract syntax tree edge from a parent node to a child node. | none | none | none |
| `FLOWS_TO` | Data flow edge from the node a value flows from to the node it flows to. | none | none | none |
| `ENTRY` | Edge type that the top file node search follows from target to source, besides `PARENT_OF`. | none | none | none |
| `EXIT` | Edge type that the top file node search follows from target to source, besides `PARENT_OF`. | none | none | none |
