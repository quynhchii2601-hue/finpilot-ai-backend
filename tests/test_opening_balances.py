import io

import pytest
from openpyxl import Workbook

from finpilot_ai_backend.application.opening_balances import OpeningFileError, parse_opening_file


def test_opening_csv_parses_decimal_strings_and_balanced_totals():
    result = parse_opening_file(
        "balances.csv",
        b"account_code,description,debit,credit,currency\n111,Cash,100.2500,0,VND\n411,Equity,0,100.2500,VND\n",
    )
    assert result.row_count == 2
    assert str(result.debit_total) == "100.2500"
    assert result.debit_total == result.credit_total
    assert result.lines[0].account_code == "111"


def test_opening_csv_rejects_unbalanced_invalid_and_formula_rows():
    with pytest.raises(OpeningFileError) as unbalanced:
        parse_opening_file("balances.csv", b"account_code,debit,credit\n111,100,0\n411,0,99\n")
    assert unbalanced.value.errors[0]["code"] == "debit_credit_unbalanced"
    with pytest.raises(OpeningFileError) as invalid:
        parse_opening_file("balances.csv", b"account_code,debit,credit\n111,NaN,0\n")
    assert invalid.value.errors[0]["code"] == "amount_invalid"
    with pytest.raises(OpeningFileError) as formula:
        parse_opening_file("balances.csv", b"account_code,debit,credit\n=1+1,100,0\n")
    assert formula.value.errors[0]["code"] == "formula_not_allowed"


def test_opening_csv_rejects_totals_outside_numeric_column_range():
    amount = b"9999999999999999.9999"
    content = (
        b"account_code,debit,credit\n"
        + b"111,"
        + amount
        + b",0\n"
        + b"112,"
        + amount
        + b",0\n"
        + b"411,0,"
        + amount
        + b"\n"
        + b"412,0,"
        + amount
        + b"\n"
    )
    with pytest.raises(OpeningFileError) as exc:
        parse_opening_file("balances.csv", content)
    assert exc.value.errors[0]["code"] == "total_amount_out_of_range"


def test_opening_xlsx_rejects_formula_cells_and_accepts_balanced_rows():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["account_code", "description", "debit", "credit", "currency"])
    sheet.append(["111", "Cash", 100, 0, "VND"])
    sheet.append(["411", "Equity", 0, 100, "VND"])
    buffer = io.BytesIO()
    workbook.save(buffer)
    parsed = parse_opening_file("balances.xlsx", buffer.getvalue())
    assert parsed.row_count == 2
    assert parsed.debit_total == parsed.credit_total

    formula_workbook = Workbook()
    formula_sheet = formula_workbook.active
    formula_sheet.append(["account_code", "debit", "credit"])
    formula_sheet.append(["111", "=1+1", 0])
    formula_buffer = io.BytesIO()
    formula_workbook.save(formula_buffer)
    with pytest.raises(OpeningFileError) as formula:
        parse_opening_file("balances.xlsx", formula_buffer.getvalue())
    assert formula.value.errors[0]["code"] == "formula_not_allowed"
