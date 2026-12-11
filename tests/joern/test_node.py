"""Tests of the Joern node querier (cpg2py._joern.node).

test_joern_node_accessors_read_property_keys:
    Each accessor returns the value of its property key on the greet
    METHOD node and the greet CALL node.
test_joern_node_absent_property_is_none:
    An accessor whose property key the node lacks returns None.
"""

from __future__ import annotations

from cpg2py import JoernGraph, Storage
from cpg2py._joern import JoernNode


def test_joern_node_accessors_read_property_keys(tiny: JoernGraph) -> None:
    method = tiny.node("107374182402")
    call = tiny.node("30064771083")

    assert method.label == "METHOD"
    assert method.name == "greet"
    assert method.full_name == "greet"
    assert method.signature == ""
    assert method.code == "function greet($name)"
    assert method.filename == "lib.php"
    assert method.line_number == 3
    assert call.label == "CALL"
    assert call.method_full_name == "greet"
    assert call.line_number == 7


def test_joern_node_absent_property_is_none(storage: Storage) -> None:
    storage.add_node("1")
    node = JoernNode(storage, "1")

    assert node.label is None
    assert node.name is None
    assert node.full_name is None
    assert node.method_full_name is None
    assert node.signature is None
    assert node.code is None
    assert node.filename is None
    assert node.line_number is None
