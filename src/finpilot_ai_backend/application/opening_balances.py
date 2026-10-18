"""Safe parsing and deterministic validation for opening-balance files."""

import csv
import io
import json
import re
import zipfile
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import PurePath

from openpyxl import load_workbook

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_EXPANDED_XLSX_BYTES = 50 * 1024 * 1024
MAX_ROWS = 10_000
MAX_ROW_ERRORS = 100
REQUIRED_HEADERS = {"account_code", "debit", "credit"}
ALLOWED_HEADERS = REQUIRED_HEADERS | {"description", "currency"}
MAX_AMOUNT = Decimal("9999999999999999.9999")


@dataclass(frozen=True, slots=True)
class OpeningLineInput:
    line_number: int
    account_code: str
    description: str | None
    debit: Decimal
    credit: Decimal
    currency: str
    raw_row_json: str


@dataclass(frozen=True, slots=True)
class ParsedOpeningFile:
    lines: list[OpeningLineInput]
    debit_total: Decimal
    credit_total: Decimal
    row_count: int


class OpeningFileError(ValueError):
    def __init__(self, errors: list[dict[str, object]]) -> None:
        super().__init__("Opening balance file is invalid.")
        self.errors = errors[:MAX_ROW_ERRORS]


def parse_opening_file(filename: str, content: bytes) -> ParsedOpeningFile:
    if not content or len(content) > MAX_FILE_BYTES:
        raise OpeningFileError([{"row": 0, "field": "file", "code": "file_size_invalid"}])
    extension = PurePath(filename).suffix.casefold()
    if extension == ".csv":
        rows = _parse_csv(content)
    elif extension == ".xlsx":
        rows = _parse_xlsx(content)
    else:
        raise OpeningFileError([{"row": 0, "field": "file", "code": "format_unsupported"}])
    if not rows:
        raise OpeningFileError([{"row": 1, "field": "file", "code": "no_data_rows"}])
    if len(rows) > MAX_ROWS:
        raise OpeningFileError([{"row": 0, "field": "file", "code": "row_limit_exceeded"}])
    lines: list[OpeningLineInput] = []
    errors: list[dict[str, object]] = []
    for line_number, raw in enumerate(rows, start=2):
        if not any(value not in (None, "") for value in raw.values()):
            continue
        if any(_looks_like_formula(value) for value in raw.values()):
            errors.append({"row": line_number, "field": "row", "code": "formula_not_allowed"})
            continue
        account = str(raw.get("account_code") or "").strip()
        currency = str(raw.get("currency") or "VND").strip().upper()
        description_value = raw.get("description")
        description = (
            str(description_value).strip()[:500] if description_value not in (None, "") else None
        )
        if not account or len(account) > 64:
            errors.append(
                {"row": line_number, "field": "account_code", "code": "account_code_invalid"}
            )
            continue
        if currency != "VND":
            errors.append(
                {"row": line_number, "field": "currency", "code": "currency_not_supported"}
            )
            continue
        try:
            debit = _parse_amount(raw.get("debit"), line_number, "debit")
            credit = _parse_amount(raw.get("credit"), line_number, "credit")
        except OpeningFileError as exc:
            errors.extend(exc.errors)
            continue
        if debit < 0 or credit < 0 or (debit > 0 and credit > 0):
            errors.append(
                {"row": line_number, "field": "amount", "code": "one_nonnegative_side_required"}
            )
            continue
        if debit == 0 and credit == 0:
            errors.append({"row": line_number, "field": "amount", "code": "zero_line_not_allowed"})
            continue
        lines.append(
            OpeningLineInput(
                line_number=line_number,
                account_code=account,
                description=description,
                debit=debit,
                credit=credit,
                currency=currency,
                raw_row_json=json.dumps(
                    raw, ensure_ascii=False, default=str, separators=(",", ":")
                ),
            )
        )
    if errors:
        raise OpeningFileError(errors)
    if not lines:
        raise OpeningFileError([{"row": 0, "field": "file", "code": "no_valid_rows"}])
    debit_total = sum((line.debit for line in lines), Decimal(0))
    credit_total = sum((line.credit for line in lines), Decimal(0))
    if debit_total > MAX_AMOUNT or credit_total > MAX_AMOUNT:
        raise OpeningFileError([{"row": 0, "field": "totals", "code": "total_amount_out_of_range"}])
    if debit_total != credit_total:
        raise OpeningFileError(
            [
                {
                    "row": 0,
                    "field": "totals",
                    "code": "debit_credit_unbalanced",
                    "debit_total": str(debit_total),
                    "credit_total": str(credit_total),
                }
            ]
        )
    return ParsedOpeningFile(lines, debit_total, credit_total, len(lines))


def _parse_csv(content: bytes) -> list[dict[str, object]]:
    try:
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        original_headers = reader.fieldnames or []
        headers = _normalize_headers(original_headers)
        _validate_headers(headers)
        records: list[dict[str, object]] = []
        for row_number, row in enumerate(reader, start=2):
            if None in row and row[None]:
                raise OpeningFileError(
                    [{"row": row_number, "field": "row", "code": "extra_columns"}]
                )
            records.append(
                {headers[index]: row.get(original_headers[index]) for index in range(len(headers))}
            )
        return records
    except UnicodeDecodeError as exc:
        raise OpeningFileError([{"row": 1, "field": "file", "code": "encoding_invalid"}]) from exc
    except csv.Error as exc:
        raise OpeningFileError([{"row": 1, "field": "file", "code": "csv_invalid"}]) from exc


def _parse_xlsx(content: bytes) -> list[dict[str, object]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            expanded = sum(item.file_size for item in infos)
            if expanded > MAX_EXPANDED_XLSX_BYTES:
                raise OpeningFileError(
                    [{"row": 0, "field": "file", "code": "expanded_size_exceeded"}]
                )
            if any(item.filename.startswith("xl/externalLinks/") for item in infos):
                raise OpeningFileError(
                    [{"row": 0, "field": "file", "code": "external_links_not_allowed"}]
                )
    except (zipfile.BadZipFile, OSError) as exc:
        raise OpeningFileError([{"row": 0, "field": "file", "code": "xlsx_invalid"}]) from exc
    try:
        workbook = load_workbook(
            io.BytesIO(content), read_only=True, data_only=False, keep_links=False
        )
        worksheet = workbook.active
        iterator = worksheet.iter_rows(values_only=False)
        header_cells = next(iterator, ())
        headers = _normalize_headers([cell.value for cell in header_cells])
        _validate_headers(headers)
        records: list[dict[str, object]] = []
        for cells in iterator:
            if len(records) >= MAX_ROWS:
                raise OpeningFileError([{"row": 0, "field": "file", "code": "row_limit_exceeded"}])
            formula_cell = next((cell for cell in cells if cell.data_type == "f"), None)
            if formula_cell is not None:
                raise OpeningFileError(
                    [
                        {
                            "row": formula_cell.row,
                            "field": "row",
                            "code": "formula_not_allowed",
                        }
                    ]
                )
            records.append(
                {
                    headers[index]: cell.value
                    for index, cell in enumerate(cells)
                    if index < len(headers)
                }
            )
        workbook.close()
        return records
    except OpeningFileError:
        raise
    except Exception as exc:
        raise OpeningFileError([{"row": 1, "field": "file", "code": "xlsx_invalid"}]) from exc


def _normalize_headers(values: list[object]) -> list[str]:
    headers = [
        re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().casefold()).strip("_")
        for value in values
    ]
    if len(headers) != len(set(headers)):
        raise OpeningFileError([{"row": 1, "field": "header", "code": "duplicate_headers"}])
    return headers


def _validate_headers(headers: list[str]) -> None:
    if not REQUIRED_HEADERS.issubset(headers) or set(headers) - ALLOWED_HEADERS:
        raise OpeningFileError([{"row": 1, "field": "header", "code": "headers_unsupported"}])


def _parse_amount(value: object, row: int, field: str) -> Decimal:
    try:
        if value is None or isinstance(value, bool):
            raise InvalidOperation
        amount = Decimal(str(value).strip().replace(",", ""))
        if not amount.is_finite() or amount > MAX_AMOUNT or amount.as_tuple().exponent < -4:
            raise InvalidOperation
        return amount
    except (InvalidOperation, ValueError, TypeError, AttributeError) as exc:
        raise OpeningFileError([{"row": row, "field": field, "code": "amount_invalid"}]) from exc


def _looks_like_formula(value: object) -> bool:
    if not isinstance(value, str):
        return False
    stripped = value.lstrip()
    return stripped.startswith(("=", "+", "@")) or bool(
        stripped.startswith("-") and not _is_negative_decimal(stripped)
    )


def _is_negative_decimal(value: str) -> bool:
    try:
        Decimal(value)
        return True
    except InvalidOperation:
        return False
