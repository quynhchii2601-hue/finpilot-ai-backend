from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException

from finpilot_ai_backend.application.accounting.engine import (
    LineValue,
    decimal_amount,
    validate_lines,
)


def test_double_entry_requires_exact_decimal_balance():
    validate_lines(
        [
            LineValue(uuid4(), Decimal("100.1000"), Decimal("0")),
            LineValue(uuid4(), Decimal("0"), Decimal("100.1000")),
        ]
    )


@pytest.mark.parametrize("value", [1.25, True, "NaN", "Infinity", "-0.01", "1.00001"])
def test_money_rejects_float_nonfinite_negative_and_excess_precision(value):
    with pytest.raises(HTTPException):
        decimal_amount(value)


def test_double_entry_rejects_unbalanced_or_two_sided_lines():
    with pytest.raises(HTTPException):
        validate_lines(
            [
                LineValue(uuid4(), Decimal("100"), Decimal("0")),
                LineValue(uuid4(), Decimal("0"), Decimal("99")),
            ]
        )


def test_double_entry_rejects_balanced_aggregate_over_numeric_column_limit():
    with pytest.raises(HTTPException):
        validate_lines(
            [
                LineValue(uuid4(), Decimal("9999999999999999.9999"), Decimal("0")),
                LineValue(uuid4(), Decimal("0"), Decimal("9999999999999999.9999")),
                LineValue(uuid4(), Decimal("0.0001"), Decimal("0")),
                LineValue(uuid4(), Decimal("0"), Decimal("0.0001")),
            ]
        )
    with pytest.raises(HTTPException):
        validate_lines(
            [
                LineValue(uuid4(), Decimal("10"), Decimal("10")),
                LineValue(uuid4(), Decimal("0"), Decimal("20")),
            ]
        )
