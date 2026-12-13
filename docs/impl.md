# cpg2py Implementation Notes

Paired designs: [design-storage.md](design-storage.md), [design-storage-base-layer.md](design-storage-base-layer.md), [design-formats.md](design-formats.md), [design-querier.md](design-querier.md), [design-cpg.md](design-cpg.md), [design-joern.md](design-joern.md).

## APIs

- **[csv]** `DictReader(file, delimiter="\t")` — the first row is the header; a row shorter than the header fills the missing columns with `None`, and `row.get(column)` returns `None` for a column the header lacks.
- **[csv]** `csv.reader(file)` with the default dialect reads neo4jcsv data files: cells are comma-separated and quoted with `"` when they hold a comma, quote or line break.
- **[csv]** `csv.field_size_limit(n)` sets the longest cell a reader accepts, 131072 characters by default, for the whole process and returns the limit it replaces; a longer cell raises `csv.Error`. The phpjoern CSV reader and the neo4jcsv reader read each file inside a `LongCells` block (`src/cpg2py/_csv_cells.py`). The blocks that run at one time in the process are counted under one lock: the first to begin sets the limit to `2**31 - 1` and keeps the limit it replaces, and the last to end restores that limit, so a read in one thread keeps the raised limit while a read in another thread ends. While a block runs, a csv reader of the host program also reads under the raised limit, and a limit the host program sets in that time is replaced when the last block ends.
- **[json]** `json.dump(obj, file, ensure_ascii=False, indent=2)` — writes non-ASCII characters unescaped; a value that is not JSON-serializable raises `TypeError` after part of the file is written. A value that holds itself, such as a list appended to itself, raises `ValueError` from `json.dump` and `json.dumps`; the writers of the JSON file and of the phpjoern CSV pair raise it as `TypeError`.
- **[json]** `json.load(file)` — invalid JSON raises `json.JSONDecodeError`, bytes that are not UTF-8 raise `UnicodeDecodeError`, both subclasses of `ValueError`, and values nested deeper than the decoder reads raise `RecursionError`; the JSON reader raises each as `FormatError`.
- **[array]** `array("q").frombytes(b)` reads native byte order; flatgraph arrays are little-endian, so call `byteswap()` when `sys.byteorder == "big"`.
- **[struct]** `struct.unpack_from("<q", raw, 8)` reads the flatgraph manifest offset.
- **[zstandard]** `ZstdDecompressor().decompress(data, max_output_size=n)` — needs `max_output_size` when the frame omits its content size; `ZstdCompressor().compress(data)` writes the content size into the frame.
- **[compression.zstd]** (Python 3.14 and later) `compression.zstd.decompress(data)` and `compress(data)` — decompress and compress one zstd frame with the standard library.
- **[importlib.resources]** `files("cpg2py._formats").joinpath("schema-4.0.655.json").read_text("utf-8")` reads the bundled schema.
- **[xml.etree.ElementTree]** `iterparse(path, events=("end",))` reads a GraphML file element by element; `elem.clear()` after each `<node>` and `<edge>` keeps memory bounded.
- **[os]** `os.replace(tmp, path)` renames atomically within one file system, so the temporary file is created in the target directory.

## Libraries

- cpg2py requires Python 3.11 or later (`requires-python = ">=3.11"`). On Python 3.11–3.13, flatgraph files require `zstandard>=0.22 ; python_full_version < '3.14'`.
- Build backend: `uv_build` `>=0.9.0,<0.14`; the wheel ships `py.typed` and `cpg2py/_formats/schema-4.0.655.json`.
- Development group: `mypy>=1.14`, `pytest>=8.3`, `pytest-cov>=5.0`, `ruff>=0.15`.

## Developer instructions

- Clone: `git clone https://github.com/samhsu-dev/cpg2py.git && cd cpg2py`.
- `uv sync` — creates `.venv` with the package and the development group.
- `uv run ruff format --check` — checks the format of Python files and of Python code blocks in `README.md` and `docs/*.md`; `uv run ruff format` rewrites them.
- `uv run ruff check` — enforce `E`, `W`, `F`, `I`, `N`, `UP`, `B`, `C4`, `SIM`, `PLC2701`, `D`, `PLR0913`, `PLR0915`, `RET503`, `S101`, `T10`, `T20`, `PT009` and `PT027`. Preview rules require explicit selection. Exclude `UP042` because `StrEnum` changes what `str()` returns for an enumeration member. Use Google docstrings, limit functions to five arguments and require `from __future__ import annotations`. Limit lines to 88 characters and docstrings and comments to 72. Tests skip `PLC2701`, `D`, `S101` and `PLR0913`.
- `uv run mypy` — strict mode over `src`.
- `uv run pytest --cov` — runs `tests/` with coverage; warnings fail a test, except `DeprecationWarning`.
- `uv build` — writes the source distribution and the wheel of the version in `pyproject.toml` to `dist/`; `uv publish` uploads them to PyPI.
- `CPG2PY_JOERN=<joern-cli folder> uv run pytest tests/test_joern_roundtrip.py` — runs the write-back tests against a Joern 4 installation; without the variable they are skipped.
- `tests/data/` holds small graph files of one PHP program in every graph file format, produced by Joern 4.0.655 (flatgraph and exports) and Joern 2.0.448 (OverflowDB).
- `tests/data/tiny-odb.bin` is the OverflowDB file that `joern-parse --language php` of Joern 2.0.448 writes for the whole program.
- `tests/data/tiny-odb-partial.bin` is the OverflowDB file Joern 2.0.448 writes for that program when its PHP AST pass fails: it holds only the `META_DATA`, `FILE`, `NAMESPACE` and two `NAMESPACE_BLOCK` nodes and their `REF` and `SOURCE_FILE` edges.
- Regenerate the bundled schema with `joern --script tools/dump_schema.sc --param out=src/cpg2py/_formats/schema-<version>.json`.
- Use `from __future__ import annotations` in every module to postpone evaluation of forward references and `array` type annotations.
- Public names are re-exported from `cpg2py/__init__.py` and listed in its `__all__`; modules and packages with a leading underscore are private.

## Design-specific

### design-storage-base-layer.md

- `GraphBuilder.freeze` matches the edges `add_in_edges` named with one dict per edge type, keyed by `source * node count + target`, so that its peak memory follows the largest edge type and not the edge count.
- A dict emptied by `pop` keeps its table until it is freed.
- `add_edge` records an edge key only when one is given.
- The flatgraph reader passes one shared empty mapping for edges without a property value.
- The flatgraph reader reuses each node identifier string, whose hash is then computed once.

### design-formats.md

- Flatgraph manifest node entries list every node kind of the schema, also with node count `0`; property and edge entries exist only for pairs that some node holds.
- Flatgraph count arrays have node count + 1 entries with a trailing `0`; the values of position `seq` start at the sum of the counts before it.
- Joern 4.0.655 writes most value arrays with exactly the counted values, and the writer writes exactly the counted values.
- In `tests/data/tiny-fg.bin` the string arrays of `TYPE_FULL_NAME`, `DYNAMIC_TYPE_HINT_FULL_NAME`, `METHOD_FULL_NAME` and `OVERLAYS` of the node labels `CALL`, `IDENTIFIER`, `LOCAL`, `MEMBER`, `META_DATA`, `METHOD_PARAMETER_IN` and `METHOD_RETURN` carry trailing `-1` entries past the counted values, which readers ignore.
- An edge property value array of a flatgraph edge entry has one value per counted neighbor, in both directions.
- Flatgraph keeps one property slot per direction: adding an edge and `setEdgeProperty` write the value into both, and serialization writes each direction's array separately; only `AddUnsafeHalfEdge` writes one direction, and deserialization checks no agreement.
- In `tests/data/tiny-fg.bin`, which holds parallel edges, the incoming `REACHING_DEF` values equal the outgoing ones edge for edge, parallel edges in the same order.
- A flatgraph edge entry has `inout` `0` for incoming and `1` for outgoing.
- Array type names in Joern 4.0.655 files are `int` (int32; counts, integer values and string pool lengths), `string` (int32 index into the string pool, `-1` for no value), `bool` (1 byte), `ref` (int64 `kind << 32 | seq`; neighbors and reference values) and `byte` (the string pool bytes). The reader also accepts `long`, `short`, `float` and `double`.
- The string pool lengths are UTF-8 byte lengths: Joern 4.0.655 loads a written file whose method name holds non-ASCII characters with the name intact.
- Joern 4.0.655 lists `deletions` as `null` when a node kind has no deleted position, and accepts a list of positions from the writer.
- The incoming neighbor arrays of a Joern 4.0.655 file are not ordered by source identifier, and `reachableByFlows` picks among paths of equal length by that order, so the reader keeps it and the writer writes it back.
- `reachableByFlows` of Joern 4.0.655 can return different paths among paths of equal length on two `importCpg` calls of one byte-identical file; on `tests/data/tiny-fg.bin` every import gives the same flows.
- The round-trip test compares flows node for node only on `tests/data/tiny-fg.bin`, and compares the edge entries of the saved file with those of the original directly.
- The schema dump reads property types and quantities from `GraphSchema.getNodePropertyFormalType` and `getNodePropertyFormalQuantity` per node kind and property; `*TypeWithDefault` is never returned, so the defaults come from the zero-argument methods of `PropertyDefaults`, with names converted from camel case to upper snake case.
- The Joern 4.0.655 launch scripts call `greadlink`; on macOS without GNU coreutils a script on `PATH` named `greadlink` that runs `readlink "$@"` suffices. `tools/make_test_data.sh` creates one when it is missing.
- `JOERN=<joern-cli folder> tools/make_test_data.sh` regenerates `tests/data/tiny-fg.bin` and `tests/data/tiny-exp/` from `tests/data/tiny-src/`; it parses a copy in `/tmp/cpg2py-tiny` so that the `ROOT` of the `META_DATA` node names no developer folder.
- The edge property is named `VARIABLE` in the schema and neo4jcsv, `property` in GraphML and `EdgeProperty` in GraphSON.
- An OverflowDB file of Joern 2.0.448 is an H2 MVStore 1.4.200 file of file format 1 (overflowdb-core 1.193, `STORAGE_FORMAT_VERSION` 2 in its map `metadata`), which starts with the MVStore text header `H:2,block:…`.
- In `tests/data/tiny-odb-partial.bin` every page is a leaf page compressed with LZF, and `tests/data/tiny-odb.bin` adds two uncompressed inner pages to ten such leaf pages. Deflate pages occur in no sample.
- In the MVStore object data type, the maps `nodes` and `stringToIntMappings` hold long keys (tags 80–87 for 0 to 7, else tag 5 and a variable-length int), int values (tags 64–79 for 0 to 15, else tag 4), string keys (tags 88–103 for up to 15 code units, else tag 11) and the node records as byte arrays (tag 14, class id 1, length, bytes).
- An OverflowDB record stores each property value as the pair `[value type id, value]` with the ids of overflowdb `ValueTypes`: 0 boolean, 1 string, 2–5 byte, short, int and long, 6–7 float and double, 8 list, 9 node reference, 11 character, 12–19 arrays of byte, short, int, long, float, double, char and boolean, and 20 object array.
- A multi-valued OverflowDB property such as `OVERLAYS` is an object array of such pairs; a primitive array holds plain values.
- `NodeSerializer` calls no MessagePack binary packer, so a byte array is a MessagePack array of integers.
- `NodeDb.propertiesMapForStorage` leaves out a property whose value equals its schema default, so in `tests/data/tiny-odb-partial.bin` a `NAMESPACE_BLOCK` record lacks `ORDER`, `FILENAME` or `CODE` and the `NAMESPACE` record lacks `ORDER` and `CODE`.
- The MessagePack decoder accepts arrays and maps nested at most 64 levels deep, which bounds its recursion.
- The records of `tests/data/tiny-odb.bin` use only the value types 0, 1, 4 and 20, hold no nil value, and their incoming lists name exactly the edges of their outgoing lists.
- Reading `tests/data/tiny-odb.bin` (Joern 2.0.448) and `tests/data/tiny-fg.bin` (Joern 4.0.655) of the same source gives 186 and 193 nodes and 898 and 910 edges. Both hold the same node labels except `BINDING` and the same edge types except `BINDS`, and the edge counts per edge type `ARGUMENT`, `CALL`, `CFG`, `DOMINATE`, `EVAL_TYPE`, `PARAMETER_LINK`, `POST_DOMINATE`, `REACHING_DEF` and `RECEIVER` agree; every difference comes from the frontend versions:
  - Joern 4 adds two `BINDING` nodes with their `BINDS` and `REF` edges, a `TYPE` and a `TYPE_DECL` `add` for the method `add` (with its `AST`, `CONTAINS`, `REF` and `SOURCE_FILE` edges), a `MODIFIER` under each of the methods `add`, `greet` and `run`, and a `REF` edge from the `$this` of the field initializer `$count = 0` in the constructor to the parameter `this`.
  - The temporary of `new Counter()` is `tmp0` in Joern 2 and `run@tmp-0` in Joern 4; the constructor call has the `CODE` `Counter->__construct()` against `new Counter()`, and the constructor method `Counter->__construct` against `PUBLIC CONSTRUCTOR function __construct()`; the method `add` has the `CODE` `PUBLIC function add(this,$step)` against `PUBLIC function add($step)`; the block of `new Counter()` has the `CODE` `""` against the default `<empty>`.
  - The stub of the unresolved call `$counter->add` is `<unresolvedNamespace>\$counter->add` with parameters `p0` to `p2` in Joern 2 and `<unresolvedNamespace>.add` with `p0` and `p1` in Joern 4; the stub `<operator>.alloc` has no parameter in Joern 2 and `p0` in Joern 4. The `CALL` edges join the same calls and stubs under these names.
- php2cpg 2.0.448 runs `php --php-ini <ini> php-parser.php --with-recovery --resolve-names --json-dump <file>` and fails with `StringIndexOutOfBoundsException` when the output holds an empty line before the JSON, since it drops lines up to the first one starting with `[` by `charAt(0)`. `--frontend-args --php-ini <file>` after the other `joern-parse` arguments replaces the bundled ini, which sets only `memory_limit = -1`.
- A neo4jcsv folder holds `nodes_<label>_header.csv`, `nodes_<label>_data.csv`, `nodes_<label>_cypher.csv` and the same three per edge type with prefix `edges_`; the cypher files are import scripts and are not read.
- Joern 4.0.655 neo4jcsv node headers list some columns without a type (for example `COLUMN_NUMBER`, `HASH`, `OFFSET`); their cells are empty in every row of the tiny sample, and the reader reads such a column as `string`.
- The neo4jcsv, GraphML and GraphSON exports leave out a property of [property quantity](glossary-formats.md#property-quantity) `MULTI` that holds no value, which the flatgraph file of the same program holds as `[]` (`DYNAMIC_TYPE_HINT_FULL_NAME` in the tiny sample).
- Every other node property, edge, edge key and edge property of the three exports equals the flatgraph sample, apart from the properties of property quantity `MULTI`, which GraphML leaves out.
- In the tiny sample, the second of two parallel `REACHING_DEF` edges has an empty `VARIABLE` cell in neo4jcsv and an empty `<data>` element in GraphML, and the flatgraph file holds `""` for it.
- A GraphSON vertex property is `{"@type": "g:VertexProperty", "@value": {"@type": "g:List", "@value": [...]}}`; the edge property is `{"@type": "g:Property", "@value": <value>}` under the key `EdgeProperty`. Node identifiers are `g:Int64`, integer values `g:Int32`.
- No reference property (`evidence`, `keyValuePairs`, `node`, `tag`) occurs in any export of the tiny sample; the readers turn a reference value into `str(value)`, which only constructed GraphSON input checks.
- The node property rule (`NodeTable`) and the edge property key that the neo4jcsv, GraphML, GraphSON and OverflowDB readers share, and the value decoders of the first three, live in `_formats/_export.py`.
- `joern-export --format graphml` writes `export.xml` and `--format graphson` writes `export.json` into the output folder.
