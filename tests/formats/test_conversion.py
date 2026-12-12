"""Tests of the error conversion the readers share
(cpg2py._formats._conversion).

test_error_conversion_raises_converted_error_with_cause:
    A missing key, a value of the wrong type, a bad value and a missing
    attribute each leave the block as the error converted returns, with
    the met error as its cause.
test_error_conversion_keeps_error_of_another_type:
    An error of another type leaves the block as it is, and converted
    is not asked.
test_error_conversion_keeps_error_when_converted_returns_none:
    An error for which converted returns None leaves the block as it
    is.
test_error_conversion_block_without_error_returns_the_manager:
    The with statement gives the manager, and a block that raises
    nothing ends without an error.
test_error_conversion_base_class_converts_no_error:
    converted of ErrorConversion itself raises NotImplementedError,
    which a block that meets a bad value leaves with that value as its
    context.
"""

from __future__ import annotations

import pytest

from cpg2py._formats._conversion import ErrorConversion


class _WrappedError(Exception):
    """The error _Wrapping raises."""


class _Wrapping(ErrorConversion):
    """Converts every error but a ValueError saying "keep"."""

    def __init__(self) -> None:
        self.asked: list[Exception] = []

    def converted(self, error: Exception) -> Exception | None:
        self.asked.append(error)
        if error.args == ("keep",):
            return None
        return _WrappedError(type(error).__name__)


@pytest.mark.parametrize(
    "error",
    [KeyError("k"), TypeError("t"), ValueError("v"), AttributeError("a")],
    ids=["missing-key", "wrong-type", "bad-value", "missing-attribute"],
)
def test_error_conversion_raises_converted_error_with_cause(
    error: Exception,
) -> None:
    with pytest.raises(_WrappedError) as excinfo, _Wrapping():
        raise error

    assert excinfo.value.args == (type(error).__name__,)
    assert excinfo.value.__cause__ is error


def test_error_conversion_keeps_error_of_another_type() -> None:
    error = OSError("unreadable")
    wrapping = _Wrapping()

    with pytest.raises(OSError) as excinfo, wrapping:
        raise error

    assert excinfo.value is error
    assert wrapping.asked == []


def test_error_conversion_keeps_error_when_converted_returns_none() -> None:
    error = ValueError("keep")

    with pytest.raises(ValueError) as excinfo, _Wrapping():
        raise error

    assert excinfo.value is error
    assert excinfo.value.__cause__ is None


def test_error_conversion_block_without_error_returns_the_manager() -> None:
    wrapping = _Wrapping()

    with wrapping as given:
        pass

    assert given is wrapping
    assert wrapping.asked == []


def test_error_conversion_base_class_converts_no_error() -> None:
    error = ValueError("bad")

    with pytest.raises(NotImplementedError) as direct:
        ErrorConversion().converted(error)
    with pytest.raises(NotImplementedError) as in_block, ErrorConversion():
        raise error

    assert direct.value.args == ()
    assert in_block.value.__context__ is error
