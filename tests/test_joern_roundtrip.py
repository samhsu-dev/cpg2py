"""Round trip of flatgraph files through cpg2py and Joern 4.0.655.

The tests run only when the environment variable CPG2PY_JOERN names a
Joern 4.0.655 joern-cli folder. They load tests/data/tiny-fg.bin, and
each further cpg.bin that CPG2PY_JOERN_CPGS lists (separated by
os.pathsep), with load_joern_graph, save variants with JoernGraph.save
and query the original and each variant with Joern in one Joern run.

test_unchanged_save_gives_same_joern_results:
    A save of the unchanged graph gives the same method names, sorted
    call names, node and edge counts and REACHING_DEF count in Joern.
test_added_call_edge_appears_as_callee:
    After add_call_edge and save, cpg.call.nameExact(name).callee in
    Joern lists the added method beside the original callees.
test_removed_nodes_keep_other_node_identifiers:
    After nodes are removed, save changes no node identifier and
    cpg.all.id in Joern equals the node identifiers of the storage.
test_unchanged_save_keeps_edge_entries:
    A save of the unchanged graph writes every edge entry, incoming
    ones included, with the counts, neighbors and edge property values
    of the original file.
test_reachable_by_flows_same_after_save:
    reachableByFlows from method parameters to echo arguments gives
    flows between the same source and sink nodes on the saved file as
    on the original, and on tiny-fg.bin, where a second import of the
    original reproduces them, the same flows node for node.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from cpg2py import JoernGraph, JoernNode, load_joern_graph
from cpg2py._formats._flatgraph_file import read_file

_JOERN = os.environ.get("CPG2PY_JOERN", "")
_DATA = Path(__file__).parent / "data"
_SCRIPT = Path(__file__).parent / "joern_roundtrip" / "roundtrip.sc"
_INPUTS = [_DATA / "tiny-fg.bin"] + [
    Path(p) for p in os.environ.get("CPG2PY_JOERN_CPGS", "").split(os.pathsep) if p
]
# One Joern run imports five files per input.
_TIMEOUT = 1800
_REMOVED_LABELS = ("LITERAL", "IDENTIFIER")

pytestmark = pytest.mark.skipif(
    not _JOERN, reason="CPG2PY_JOERN names no Joern 4.0.655 joern-cli folder"
)


@dataclass
class _Variants:
    """The saved variants of one input and the facts to compare."""

    call_name: str = ""
    method_name: str = ""
    call_edge_map: dict[str, str] = field(default_factory=dict)
    removed_map: dict[str, str] = field(default_factory=dict)
    removed_ids: list[int] = field(default_factory=list)
    kept_ids: list[int] = field(default_factory=list)


def _unescape(line: str) -> str:
    out: list[str] = []
    chars = iter(line)
    for ch in chars:
        if ch == "\\":
            nxt = next(chars, "")
            out.append("\n" if nxt == "n" else nxt)
        else:
            out.append(ch)
    return "".join(out)


def _pick_call_and_method(graph: JoernGraph) -> tuple[JoernNode, JoernNode]:
    """Return the first non-operator call site and a method whose
    name no callee of that call site has."""
    call = next(
        c
        for c in graph.calls()
        if not (c.name or "<operator>").startswith("<operator>")
    )
    callee_names = {m.name for m in graph.callees(call)}
    method = next(m for m in graph.methods() if m.name not in callee_names)
    return call, method


def _write_variants(src: Path, out: Path, tag: str) -> _Variants:
    """Save the unchanged, call-edge and removed variants of src."""
    variants = _Variants()
    shutil.copyfile(src, out / f"{tag}-original.bin")
    shutil.copyfile(src, out / f"{tag}-again.bin")

    assert load_joern_graph(src).save(out / f"{tag}-same.bin") == {}

    graph = load_joern_graph(src)
    call, method = _pick_call_and_method(graph)
    variants.call_name, variants.method_name = call.name or "", method.name or ""
    graph.add_call_edge(call, method)
    variants.call_edge_map = graph.save(out / f"{tag}-call.bin")

    _write_removed(load_joern_graph(src), out / f"{tag}-removed.bin", variants)
    return variants


def _write_removed(graph: JoernGraph, path: Path, variants: _Variants) -> None:
    """Save graph without one node of each removed label and record
    the removed and kept identifiers."""
    storage = graph.storage
    for label in _REMOVED_LABELS:
        # The second node of the label leaves a deleted position before
        # kept nodes of the same node kind.
        nid = [n.node_id for n in graph.nodes_by_label(label)][1]
        storage.remove_node(nid)
        variants.removed_ids.append(int(nid))
    variants.kept_ids = sorted(int(n) for n in storage.nodes())
    variants.removed_map = graph.save(path)


def _joern_env(scratch: Path) -> dict[str, str]:
    env = dict(os.environ)
    if sys.platform == "darwin" and shutil.which("greadlink") is None:
        # The joern launcher calls greadlink on macOS.
        shim = scratch / "bin"
        shim.mkdir()
        greadlink = shim / "greadlink"
        greadlink.write_text('#!/bin/sh\nexec readlink "$@"\n')
        greadlink.chmod(greadlink.stat().st_mode | stat.S_IXUSR)
        env["PATH"] = f"{shim}{os.pathsep}{env.get('PATH', '')}"
    return env


@dataclass
class _Run:
    """The variants of each input and the Joern query results."""

    out: Path
    files: Path
    variants: dict[str, _Variants]

    def query(self, tag: str, variant: str, name: str) -> list[str]:
        text = (self.out / f"{tag}-{variant}.{name}.txt").read_text("utf-8")
        return [_unescape(line) for line in text.split("\n")] if text else []


@pytest.fixture(scope="module")
def joern_run(tmp_path_factory: pytest.TempPathFactory) -> _Run:
    """Save the variants of every input; query them in one Joern run."""
    scratch = tmp_path_factory.mktemp("joern_roundtrip")
    files, out = scratch / "files", scratch / "out"
    files.mkdir()
    out.mkdir()
    variants: dict[str, _Variants] = {}
    jobs: list[str] = []
    for i, src in enumerate(_INPUTS):
        tag = f"in{i}"
        v = variants[tag] = _write_variants(src, files, tag)
        for variant in ("original", "again", "same", "call", "removed"):
            call_name = v.call_name if variant in ("original", "call") else ""
            path = files / f"{tag}-{variant}.bin"
            jobs.append(f"{tag}-{variant}\t{path}\t{call_name}")
    _run_joern(scratch, jobs, out)
    return _Run(out, files, variants)


def _run_joern(scratch: Path, jobs: list[str], out: Path) -> None:
    """Run the query script over the jobs, one Joern process for all,
    with the results under out and the log in scratch."""
    job_file = scratch / "jobs.tsv"
    job_file.write_text("\n".join(jobs) + "\n", "utf-8")
    params = ["--param", f"jobs={job_file}", "--param", f"out={out}"]
    result = subprocess.run(
        [str(Path(_JOERN) / "joern"), "--script", str(_SCRIPT), *params],
        cwd=scratch,
        env=_joern_env(scratch),
        capture_output=True,
        text=True,
        timeout=_TIMEOUT,
        check=False,
    )
    (scratch / "joern.log").write_text(result.stdout + result.stderr, "utf-8")
    assert result.returncode == 0, result.stdout[-4000:] + result.stderr[-4000:]


_TAGS = [pytest.param(f"in{i}", id=p.name) for i, p in enumerate(_INPUTS)]


@pytest.mark.parametrize("tag", _TAGS)
def test_unchanged_save_gives_same_joern_results(joern_run: _Run, tag: str) -> None:
    for name in ("methods", "calls", "nodes", "edges", "reaching_def"):
        original = joern_run.query(tag, "original", name)
        assert original
        assert joern_run.query(tag, "same", name) == original, name


@pytest.mark.parametrize("tag", _TAGS)
def test_added_call_edge_appears_as_callee(joern_run: _Run, tag: str) -> None:
    v = joern_run.variants[tag]
    assert v.call_edge_map == {}
    original = joern_run.query(tag, "original", "callee")
    assert v.method_name not in original
    assert joern_run.query(tag, "call", "callee") == sorted([*original, v.method_name])


@pytest.mark.parametrize("tag", _TAGS)
def test_removed_nodes_keep_other_node_identifiers(joern_run: _Run, tag: str) -> None:
    v = joern_run.variants[tag]
    assert v.removed_map == {}
    joern_ids = [int(i) for i in joern_run.query(tag, "removed", "ids")]
    original_ids = {int(i) for i in joern_run.query(tag, "original", "ids")}
    assert joern_ids == v.kept_ids
    assert set(joern_ids) == original_ids - set(v.removed_ids)


def _edge_entries(path: Path) -> dict[tuple[str, str, int], tuple[Any, ...]]:
    """Counts, neighbors and edge property values of each edge entry."""
    file = read_file(path)
    pool = file.strings()
    entries = {}
    for e in file.manifest["edges"]:
        values = None
        if e["property"]:
            values = [pool[i] if i >= 0 else None for i in file.array(e["property"])]
        entries[(e["nodeLabel"], e["edgeLabel"], e["inout"])] = (
            list(file.array(e["qty"])),
            list(file.array(e["neighbors"])),
            values,
        )
    return entries


@pytest.mark.parametrize("tag", _TAGS)
def test_unchanged_save_keeps_edge_entries(joern_run: _Run, tag: str) -> None:
    files = joern_run.files
    assert _edge_entries(files / f"{tag}-same.bin") == _edge_entries(
        files / f"{tag}-original.bin"
    )


def _flow_ends(flows: list[str]) -> list[tuple[str, str]]:
    return sorted((path.split(",")[0], path.split(",")[-1]) for path in flows)


@pytest.mark.parametrize("tag", _TAGS)
def test_reachable_by_flows_same_after_save(joern_run: _Run, tag: str) -> None:
    original = joern_run.query(tag, "original", "flows")
    same = joern_run.query(tag, "same", "flows")
    assert original
    assert _flow_ends(same) == _flow_ends(original)
    if tag == "in0":
        # Joern picks among equal paths the same way on every import of
        # tiny-fg.bin, so the flows match node for node.
        assert joern_run.query(tag, "again", "flows") == original
        assert same == original
