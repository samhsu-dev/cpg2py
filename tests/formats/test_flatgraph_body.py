"""Tests of the bytes of a flatgraph file under construction
(cpg2py._formats._flatgraph_body).

test_flatgraph_body_string_gives_one_index_per_distinct_value:
    A value takes the next index of the string pool when it is new and
    its earlier index when it repeats.
test_flatgraph_body_array_descriptor_names_the_appended_frame:
    The descriptor of an appended array holds its type, the offset
    after the header and the lengths of its frame, and the finished
    file gives the array back at that descriptor.
test_flatgraph_body_finish_reads_back_manifest_and_string_pool:
    The finished file starts with the magic bytes and reads back with
    the given manifest and the strings in index order, a string
    outside ASCII included.
"""

from __future__ import annotations

from array import array

from cpg2py._formats._flatgraph_body import FlatgraphBody
from cpg2py._formats._flatgraph_file import MAGIC, FlatgraphFile


def test_flatgraph_body_string_gives_one_index_per_distinct_value() -> None:
    body = FlatgraphBody()

    found = [body.string(value) for value in ("a", "b", "a", "", "b")]

    assert found == [0, 1, 0, 2, 1]


def test_flatgraph_body_array_descriptor_names_the_appended_frame() -> None:
    body = FlatgraphBody()

    first = body.array("int", array("i", [1, -2, 3]))
    second = body.array("long", array("q", [1 << 40]))
    file = FlatgraphFile.from_bytes("built", body.finish({}))

    assert (first["type"], first["decompressedLength"]) == ("int", 12)
    assert first["startOffset"] == len(MAGIC) + 8
    assert second["startOffset"] == first["startOffset"] + first["compressedLength"]
    assert list(file.array(first)) == [1, -2, 3]
    assert list(file.array(second)) == [1 << 40]


def test_flatgraph_body_finish_reads_back_manifest_and_string_pool() -> None:
    body = FlatgraphBody()
    for value in ("METHOD", "né", ""):
        body.string(value)
    manifest = {"version": 1, "nodes": [], **body.string_pool()}

    raw = body.finish(manifest)

    file = FlatgraphFile.from_bytes("built", raw)
    assert raw[: len(MAGIC)] == MAGIC
    assert file.manifest == manifest
    assert file.strings() == ["METHOD", "né", ""]
