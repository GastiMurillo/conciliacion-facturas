"""Shared normalization functions.

Both excel_reader and gpt_parser call normalize_row() so that matching
and comparison always work on the same canonical form regardless of source.
"""

import re
from datetime import date

import pandas as pd

from config import AMOUNT_FIELDS, DATE_FIELDS, CURRENCY_ALIASES


def normalize_invoice_number(raw) -> str | None:
    """Normalize invoice number for matching.

    Invoice numbers are treated as exact strings — no digit-stripping.
    Only technical artifacts are cleaned:
    - Whitespace trimmed, converted to uppercase
    - Excel scientific notation resolved: '1E+08' → '100000000'
    - Error / blank values → None
    """
    if raw is None:
        return None
    s = str(raw).strip().upper().replace(" ", "")
    if not s or s in ("#ERROR!", "NAN", "NONE", "#N/A"):
        return None

    # Excel sometimes stores numeric invoice numbers in scientific notation.
    # Detect pure-numeric scientific notation (no letters other than E and +/-).
    if re.match(r"^[\d,\.]+(E[+\-]?\d+)?$", s):
        try:
            num = float(s.replace(",", "."))
            if num == int(num):
                s = str(int(num))
        except (ValueError, OverflowError):
            pass

    return s


_DATE_FORMATS = (
    "%Y-%m-%d",        # ISO — most common from GPT and pandas read_excel
    "%d/%m/%Y",        # Argentine DD/MM/YYYY
    "%d-%m-%Y",
    "%Y-%m-%d %H:%M:%S",  # datetime with time component
)


def normalize_date(raw) -> date | None:
    if raw is None:
        return None
    if isinstance(raw, date):
        return raw
    s = str(raw).strip()
    for fmt in _DATE_FORMATS:
        try:
            from datetime import datetime
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # Fallback: let pandas infer (suppresses the dayfirst ambiguity warning
    # because explicit formats above already handled the common cases).
    try:
        return pd.to_datetime(s, dayfirst=True).date()
    except Exception:
        return None


def normalize_vendor_name(raw) -> str | None:
    if raw is None:
        return None
    return str(raw).strip().casefold()


def normalize_amount(raw) -> float | None:
    """Parse numeric strings in either European (1.234,56) or US (1,234.56) format."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", "#error!"):
        return None

    # Strip everything that is not a digit, dot, comma, or leading minus.
    cleaned = re.sub(r"[^\d.,-]", "", s)
    if not cleaned:
        return None

    # Determine format: if both separators present, the last one is decimal.
    dot_pos   = cleaned.rfind(".")
    comma_pos = cleaned.rfind(",")

    if dot_pos != -1 and comma_pos != -1:
        if comma_pos > dot_pos:
            # European format: 1.234,56
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # US format: 1,234.56
            cleaned = cleaned.replace(",", "")
    elif comma_pos != -1:
        # Could be thousands (1,000) or decimal (1,5).
        # If there are exactly 3 digits after the comma, treat as thousands.
        after_comma = cleaned.split(",")[-1]
        if len(after_comma) == 3:
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", ".")
    # else: only dots or neither — leave as-is

    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def normalize_currency(raw) -> str | None:
    if raw is None:
        return None
    cleaned = str(raw).strip().upper()
    return CURRENCY_ALIASES.get(cleaned, cleaned)


# Maps internal field name → normalization function.
_FIELD_NORMALIZERS = {
    "invoice_number": normalize_invoice_number,
    "invoice_date":   normalize_date,
    "vendor_name":    normalize_vendor_name,
    "currency":       normalize_currency,
}


def normalize_row(data: dict) -> dict:
    """Apply correct normalization to each field in a dict keyed by internal names."""
    result = {}
    for field, value in data.items():
        if field.startswith("_"):
            result[field] = value
            continue
        if field in AMOUNT_FIELDS:
            result[field] = normalize_amount(value)
        elif field in DATE_FIELDS:
            result[field] = normalize_date(value)
        elif field in _FIELD_NORMALIZERS:
            result[field] = _FIELD_NORMALIZERS[field](value)
        else:
            result[field] = str(value).strip() if value is not None else None
    return result
