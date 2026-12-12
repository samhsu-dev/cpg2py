"""Tests of the conversion of decimal text to int (cpg2py._decimal).

test_decimal_int_text_that_is_not_decimal_digits_raises_value_error:
    The empty text and a text with a sign, a space, an underscore, a
    letter or a superscript digit raise ValueError, at a length below
    and above the digit limit of Python.
test_decimal_int_decimal_digits_of_another_script_convert:
    Decimal digits of another script convert as int converts them,
    also above the digit limit.
test_shown_gives_the_repr_or_names_the_type_of_a_long_int:
    shown gives repr of a value; an int above the digit limit, alone
    or inside a list, is named by its type, and a tuple that holds
    one keeps its other items.
"""

from __future__ import annotations

from typing import Any

import pytest

from cpg2py._decimal import decimal_int, shown

_LONG = "7" * 4301
_ARABIC_ONE = "١"
_ARABIC_TWO = "٢"


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        # texts that int accepts
        pytest.param("+12", id="plus"),
        pytest.param("-12", id="minus"),
        pytest.param(" 12 ", id="spaces"),
        pytest.param("1_2", id="underscore"),
        # texts that int refuses
        pytest.param("12x", id="letter"),
        pytest.param("²", id="superscript-two"),
        # the same faults above the digit limit
        pytest.param("+" + _LONG, id="long-plus"),
        pytest.param("-" + _LONG, id="long-minus"),
        pytest.param(" " + _LONG + " ", id="long-spaces"),
        pytest.param("7_" + _LONG, id="long-underscore"),
        pytest.param(_LONG + "x", id="long-letter"),
    ],
)
def test_decimal_int_text_that_is_not_decimal_digits_raises_value_error(
    text: str,
) -> None:
    with pytest.raises(ValueError, match="not decimal digits") as excinfo:
        decimal_int(text)

    assert excinfo.value.args == (f"not decimal digits: {text[:40]!r}",)


@pytest.mark.parametrize(
    ("text", "ones"),
    [
        pytest.param(_ARABIC_ONE + _ARABIC_TWO, "12", id="below-the-limit"),
        pytest.param(_ARABIC_ONE * 4301, "1" * 4301, id="above-the-limit"),
    ],
)
def test_decimal_int_decimal_digits_of_another_script_convert(
    text: str, ones: str
) -> None:
    assert decimal_int(text) == decimal_int(ones)
    assert decimal_int(ones) % 10**9 == int(ones[-9:])


@pytest.mark.parametrize(
    ("value", "text"),
    [
        pytest.param("a", "'a'", id="text"),
        pytest.param(("a", 7), "('a', 7)", id="tuple"),
        pytest.param(10**4300, "<int too long to write>", id="long-int"),
        pytest.param([10**4300], "<list too long to write>", id="list-of-long-int"),
        pytest.param(
            ("a", 10**4300), "('a', <int too long to write>)", id="tuple-of-long-int"
        ),
    ],
)
def test_shown_gives_the_repr_or_names_the_type_of_a_long_int(
    value: Any, text: str
) -> None:
    assert shown(value) == text
