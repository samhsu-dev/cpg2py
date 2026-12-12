"""Tests of the schema file error conversion
(cpg2py._formats._schema_reading).

test_typed_returns_value_of_a_stated_type:
    typed returns a value that is an instance of the type, or of one
    type of a tuple.
test_reading_keeps_error_of_another_type:
    An error that is neither a missing key nor a malformed entry
    leaves the block as it is.
test_reading_names_schema_until_an_element_is_set:
    Before the block sets element, a problem names "schema".
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py._exceptions import SchemaError
from cpg2py._formats._schema_reading import Reading, typed


@pytest.mark.parametrize(
    ("value", "types"),
    [
        ("4.0.655", str),  # one type
        (None, (str, type(None))),  # the second type of a tuple
        ({}, dict),  # an empty value
    ],
    ids=["one-type", "tuple-of-types", "empty-dict"],
)
def test_typed_returns_value_of_a_stated_type(value: Any, types: Any) -> None:
    assert typed(value, types) is value


def test_reading_keeps_error_of_another_type() -> None:
    error = OSError("unreadable")

    with pytest.raises(OSError) as excinfo, Reading():
        raise error

    assert excinfo.value is error


def test_reading_names_schema_until_an_element_is_set() -> None:
    with pytest.raises(SchemaError) as excinfo, Reading():
        raise KeyError("version")

    assert excinfo.value.problems == ["schema: missing key 'version'"]
