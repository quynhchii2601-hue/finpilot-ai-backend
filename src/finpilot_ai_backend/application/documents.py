"""Document upload validation independent of storage and HTTP layers."""

import hashlib
import hmac
import json
import warnings
from datetime import date
from decimal import Decimal, InvalidOperation
from io import BytesIO
from pathlib import PurePath, PureWindowsPath

from defusedxml import ElementTree as SafeET
from PIL import Image, UnidentifiedImageError

ALLOWED_TYPES: dict[str, tuple[str, ...]] = {
    ".pdf": ("application/pdf",),
    ".xml": ("application/xml", "text/xml"),
    ".jpg": ("image/jpeg",),
    ".jpeg": ("image/jpeg",),
    ".png": ("image/png",),
}


class DocumentValidationError(ValueError):
    pass


def invoice_business_fingerprint(
    supplier_tax_id: str,
    invoice_number: str,
    issue_date: date,
    gross_total: Decimal,
    secret: bytes,
) -> bytes:
    """Versioned P06 duplicate key: keyed hash avoids storing raw invoice identifiers."""
    if not secret:
        raise DocumentValidationError("A duplicate-detection key must be configured.")
    try:
        if not isinstance(gross_total, Decimal):
            raise TypeError("gross_total must use Decimal")
        amount = gross_total
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise DocumentValidationError("Invoice total is invalid.") from exc
    if not amount.is_finite() or amount < 0:
        raise DocumentValidationError("Invoice total is invalid.")
    tax_id = "".join(supplier_tax_id.casefold().split())
    number = "".join(invoice_number.casefold().split())
    if not tax_id or not number:
        raise DocumentValidationError("Supplier tax ID and invoice number are required.")
    canonical = json.dumps(
        [tax_id, number, issue_date.isoformat(), format(amount.normalize(), "f")],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.digest(secret, b"finpilot-invoice-duplicate-v1\x00" + canonical, hashlib.sha256)


def normalize_filename(filename: str) -> str:
    value = filename.strip()
    if not value or len(value) > 255 or "\x00" in value:
        raise DocumentValidationError("Invalid filename.")
    if PurePath(value).name != value or PureWindowsPath(value).name != value:
        raise DocumentValidationError("Path components are not allowed in filenames.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise DocumentValidationError("Control characters are not allowed in filenames.")
    return value


def validate_declared_file(filename: str, content_type: str, size: int, max_bytes: int) -> str:
    safe_name = normalize_filename(filename)
    if size <= 0 or size > max_bytes:
        raise DocumentValidationError("File size is outside the allowed range.")
    extension = PurePath(safe_name).suffix.casefold()
    accepted = ALLOWED_TYPES.get(extension)
    if accepted is None or content_type.casefold() not in accepted:
        raise DocumentValidationError("File extension and content type are not supported.")
    return content_type.casefold()


def sniff_file(filename: str, declared_content_type: str, content: bytes, max_bytes: int) -> str:
    content_type = validate_declared_file(filename, declared_content_type, len(content), max_bytes)
    extension = PurePath(filename).suffix.casefold()
    if extension == ".pdf":
        if not content.lstrip()[:1024].startswith(b"%PDF-"):
            raise DocumentValidationError("File signature does not match PDF.")
    elif extension == ".xml":
        try:
            SafeET.fromstring(content)
        except Exception as exc:
            raise DocumentValidationError(
                "XML is malformed or contains forbidden declarations."
            ) from exc
    elif extension in {".jpg", ".jpeg", ".png"}:
        expected = "JPEG" if extension in {".jpg", ".jpeg"} else "PNG"
        signature_ok = (
            content.startswith(b"\xff\xd8\xff")
            if expected == "JPEG"
            else content.startswith(b"\x89PNG\r\n\x1a\n")
        )
        if not signature_ok:
            raise DocumentValidationError("File signature does not match the declared image type.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                Image.MAX_IMAGE_PIXELS = 40_000_000
                with Image.open(BytesIO(content)) as image:
                    if image.format != expected:
                        raise DocumentValidationError("Image content does not match its extension.")
                    image.verify()
        except (
            UnidentifiedImageError,
            OSError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ) as exc:
            raise DocumentValidationError(
                "Image is invalid or exceeds safe decoding limits."
            ) from exc
    return content_type
