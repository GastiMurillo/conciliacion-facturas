import pandas as pd

from config import EXCEL_COLUMN_MAP, EXCEL_HEADER_ROW
from reconciler.normalizer import normalize_row

_INVALID_VALUES = {"#error!", "nan", "none", "#n/a", "#ref!", "#value!", "#name?", "#div/0!"}


class ExcelReadError(Exception):
    pass


def read_master(filepath: str) -> list[dict]:
    """Read master Excel/CSV. Returns list of normalized row dicts.

    Each dict uses internal field names (values of EXCEL_COLUMN_MAP).
    Private keys prefixed with _ are metadata, not invoice fields.
    """
    try:
        if filepath.lower().endswith(".csv"):
            df = pd.read_csv(filepath, dtype=str, header=0)
        else:
            df = pd.read_excel(filepath, dtype=str, header=EXCEL_HEADER_ROW)
    except Exception as e:
        raise ExcelReadError(f"Could not read file: {e}")

    max_col_needed = max(EXCEL_COLUMN_MAP.keys())
    if len(df.columns) <= max_col_needed:
        raise ExcelReadError(
            f"Excel has only {len(df.columns)} columns but mapping expects up to column "
            f"index {max_col_needed}. Check EXCEL_COLUMN_MAP in config.py."
        )

    rows = []
    for i, row in df.iterrows():
        raw = {}
        for col_idx, field_name in EXCEL_COLUMN_MAP.items():
            cell = row.iloc[col_idx]
            raw[field_name] = _clean_cell(cell)

        normalized = normalize_row(raw)
        # Row index in the actual Excel file (1-based):
        # header is at EXCEL_HEADER_ROW+1 (1-indexed), data starts one row below.
        normalized["_row_index"] = int(i) + EXCEL_HEADER_ROW + 2
        rows.append(normalized)

    # Drop only rows that are completely blank (every mapped field is None).
    rows = [r for r in rows if any(
        v is not None for k, v in r.items() if not k.startswith("_")
    )]

    return rows


def _clean_cell(value) -> str | None:
    """Return None for missing/error cells, stripped string otherwise."""
    if value is None:
        return None
    if isinstance(value, float) and pd.isna(value):
        return None
    s = str(value).strip()
    if not s or s.lower() in _INVALID_VALUES:
        return None
    return s
