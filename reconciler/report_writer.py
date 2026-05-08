"""Write reconciliation results to a fresh Excel workbook.

Builds output from the results list — no loading of the original file.
Sheet 1: all rows with Status, Issues, Invoice File columns, color-coded.
Sheet 2: flagged rows only.
"""

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from config import EXCEL_COLUMN_MAP

_FILL_OK      = PatternFill("solid", fgColor="D6FFD6")
_FILL_FLAGGED = PatternFill("solid", fgColor="FFD6D6")
_FILL_HEADER  = PatternFill("solid", fgColor="2F4F4F")
_FONT_HEADER  = Font(bold=True, color="FFFFFF", size=11)
_FONT_FLAGGED = Font(color="8B0000")
_ALIGN_WRAP   = Alignment(wrap_text=True, vertical="top")
_ALIGN_TOP    = Alignment(vertical="top")

# Output column order: all mapped fields in position order, then the 3 new ones.
_DATA_FIELDS = [EXCEL_COLUMN_MAP[k] for k in sorted(EXCEL_COLUMN_MAP.keys())]
_NEW_FIELDS  = ["status", "issues", "invoice_file"]
_ALL_FIELDS  = _DATA_FIELDS + _NEW_FIELDS

_SPANISH_HEADERS = {
    "invoice_date":   "Fecha",
    "invoice_number": "Nº Factura",
    "vendor_name":    "Razón Social",
    "net_amount_ars": "Neto ARS",
    "tax_amount_ars": "IVA ARS",
    "currency":       "Moneda",
    "net_amount_usd": "Neto USD",
    "exchange_rate":  "Tipo de Cambio",
    "total_net_ars":  "Total Neto ARS",
    "total_ars":      "Total ARS",
    "status":         "Estado",
    "issues":         "Observaciones",
    "invoice_file":   "Archivo PDF",
}


def write_report(results: list[dict], master_path: str, output_path: str) -> None:
    """Write reconciliation report to output_path.

    master_path is accepted for API compatibility but not used —
    all data comes from the results list.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Resultados Completos"

    _write_header(ws)
    for dest_row, result in enumerate(results, start=2):
        _write_row(ws, dest_row, result)

    _autosize_columns(ws)
    ws.freeze_panes = "A2"

    # Sheet 2 — flagged only
    flagged = [r for r in results if r.get("status") == "FLAGGED"]
    ws2 = wb.create_sheet("Solo Observaciones")
    _write_header(ws2)
    for dest_row, result in enumerate(flagged, start=2):
        _write_row(ws2, dest_row, result)
    _autosize_columns(ws2)
    ws2.freeze_panes = "A2"

    wb.save(output_path)


def _write_header(ws) -> None:
    for col, field in enumerate(_ALL_FIELDS, 1):
        cell = ws.cell(row=1, column=col, value=_SPANISH_HEADERS[field])
        cell.font      = _FONT_HEADER
        cell.fill      = _FILL_HEADER
        cell.alignment = _ALIGN_TOP


def _write_row(ws, row: int, result: dict) -> None:
    status = result.get("status", "")
    fill   = _FILL_FLAGGED if status == "FLAGGED" else _FILL_OK
    font   = _FONT_FLAGGED if status == "FLAGGED" else Font()

    for col, field in enumerate(_ALL_FIELDS, 1):
        value = result.get(field, "")
        cell  = ws.cell(row=row, column=col, value=value if value is not None else "")
        cell.fill      = fill
        cell.font      = font
        cell.alignment = _ALIGN_WRAP if field == "issues" else _ALIGN_TOP


def _autosize_columns(ws) -> None:
    for col_idx, field in enumerate(_ALL_FIELDS, 1):
        col_letter = get_column_letter(col_idx)
        max_len = len(_SPANISH_HEADERS[field])
        for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
            for cell in row:
                if cell.value:
                    line_max = max(len(line) for line in str(cell.value).split("\n"))
                    max_len  = max(max_len, line_max)
        ws.column_dimensions[col_letter].width = min(max_len + 2, 60)
