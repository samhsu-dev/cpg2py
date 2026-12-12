"""Tests of the error of an unwritable JSON value (cpg2py._json_values).

test_serializing_keeps_unicode_error_and_other_errors:
    A UnicodeError, which is a ValueError, and an error of another
    type leave the block as they are.
test_serializing_block_without_error_returns:
    A block that raises nothing ends without an error.
"""

from __future__ import annotations

import pytest

from cpg2py._json_values import Serializing


@pytest.mark.parametrize(
    "error",
    [
        # a ValueError of the file, not of the value
        UnicodeEncodeError("utf-8", "\udc80", 0, 1, "surrogates not allowed"),
        # the error of a value that is not JSON-serializable
        TypeError("Object of type set is not JSON serializable"),
        # an error of the file system
        OSError("disk"),
    ],
    ids=["unicode-error", "type-error", "os-error"],
)
def test_serializing_keeps_unicode_error_and_other_errors(error: Exception) -> None:
    with pytest.raises(type(error)) as excinfo, Serializing():
        raise error

    assert excinfo.value is error


def test_serializing_block_without_error_returns() -> None:
    with Serializing():
        text = "written"

    assert text == "written"
