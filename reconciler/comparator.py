from difflib import SequenceMatcher

from config import (
    EXCEL_COLUMN_MAP,
    DATE_FIELDS,
    ARS_AMOUNT_TOLERANCE,
    USD_AMOUNT_TOLERANCE,
    RATE_TOLERANCE,
    VENDOR_NAME_SIMILARITY_THRESHOLD,
)

# Fields compared as ARS monetary amounts.
_ARS_FIELDS = {"net_amount_ars", "tax_amount_ars", "total_net_ars", "total_ars"}
# Fields compared as USD monetary amounts.
_USD_FIELDS = {"net_amount_usd"}
# Fields compared as an exchange rate.
_RATE_FIELDS = {"exchange_rate"}
# Fields that can't be verified from a foreign commercial invoice (no TC printed).
_TC_DERIVED_FIELDS = {"exchange_rate", "net_amount_ars", "tax_amount_ars", "total_net_ars", "total_ars"}

# All Excel columns we need to compare (invoice_number is the match key — skip).
_EXCEL_FIELDS = [f for f in EXCEL_COLUMN_MAP.values() if f != "invoice_number"]


def compare(master: dict, pdf: dict, match_type: str) -> dict:
    """Compare all Excel fields between a master row and its matched PDF data.

    Returns {"status": "OK"|"FLAGGED", "issues": "plain-language description"}.
    """
    issues = []

    if match_type == "not_found":
        inv = master.get("invoice_number", "?")
        return _flagged(f"No se encontró PDF para el número de factura '{inv}'")

    if match_type == "no_invoice_number":
        return _flagged("La fila del maestro no tiene número de factura — no se puede emparejar")

    if match_type == "no_master_row":
        inv = (pdf or {}).get("invoice_number", "?")
        return _flagged(f"La factura PDF '{inv}' no tiene fila correspondiente en el maestro")

    if match_type == "duplicate_in_pdf":
        filenames = (pdf or {}).get("_filename", "?")
        inv = master.get("invoice_number", "?")
        return _flagged(
            f"Número de factura duplicado '{inv}' en múltiples PDFs: {filenames}"
        )

    if pdf is None:
        return _flagged("No hay datos PDF disponibles para comparar")

    confidence = pdf.get("_parse_confidence", "medium")
    if confidence == "failed":
        reason = pdf.get("_failure_reason", "error desconocido")
        return _flagged(f"Fallo en extracción/parseo del PDF ({reason}) — revisión manual requerida")

    # Determine TC source so we know what to compare:
    #   "pdf"  → TC printed on invoice — compare all TC-derived fields including exchange_rate
    #   "bna"  → TC fetched from BNA — compare ARS amounts but NOT exchange_rate
    #   None   → no TC available — skip all TC-derived fields
    tc_source = pdf.get("_tc_source")

    # --- Field-by-field comparison ---
    for field in _EXCEL_FIELDS:
        if field in _TC_DERIVED_FIELDS:
            if tc_source is None:
                continue  # no TC at all — skip everything TC-derived
            if tc_source == "bna" and field == "exchange_rate":
                continue  # BNA TC — skip exchange_rate comparison only
        master_val = master.get(field)
        pdf_val    = pdf.get(field)
        label      = _label(field)

        if field in _ARS_FIELDS:
            issue = _compare_amount(label, master_val, pdf_val, ARS_AMOUNT_TOLERANCE)
        elif field in _USD_FIELDS:
            issue = _compare_amount(label, master_val, pdf_val, USD_AMOUNT_TOLERANCE)
        elif field in _RATE_FIELDS:
            issue = _compare_amount(label, master_val, pdf_val, RATE_TOLERANCE)
        elif field in DATE_FIELDS:
            issue = _compare_date(label, master_val, pdf_val)
        elif field == "vendor_name":
            issue = _compare_vendor(master_val, pdf_val)
        else:
            issue = _compare_exact(label, master_val, pdf_val)

        if issue:
            issues.append(issue)

    if confidence == "low" and issues:
        issues.append("Nota: confianza de extracción GPT baja — verificar manualmente")
    elif confidence == "low":
        issues.append("Nota: confianza de extracción GPT baja — valores coinciden pero verificar")

    if issues:
        return _flagged("; ".join(issues))
    return {"status": "OK", "issues": ""}


# --- Private comparison helpers ---

def _compare_amount(label: str, master_val, pdf_val, tolerance: float) -> str | None:
    if master_val is None and pdf_val is None:
        return None
    if master_val is None:
        return f"{label}: falta en maestro (PDF tiene {_fmt(pdf_val)})"
    if pdf_val is None:
        return f"{label}: no encontrado en PDF (maestro tiene {_fmt(master_val)})"
    diff = abs(float(master_val) - float(pdf_val))
    if diff > tolerance:
        return (
            f"{label}: maestro {_fmt(master_val)}, "
            f"PDF {_fmt(pdf_val)} (dif. {_fmt(diff)})"
        )
    return None


def _compare_date(label: str, master_val, pdf_val) -> str | None:
    if master_val is None and pdf_val is None:
        return None
    if master_val is None:
        return f"{label}: falta en maestro (PDF tiene {pdf_val})"
    if pdf_val is None:
        return f"{label}: no encontrado en PDF (maestro tiene {master_val})"
    if master_val != pdf_val:
        return f"{label}: maestro {master_val}, PDF {pdf_val}"
    return None


def _compare_vendor(master_val, pdf_val) -> str | None:
    if master_val is None and pdf_val is None:
        return None
    if master_val is None:
        return f"Razón Social: falta en maestro (PDF tiene '{pdf_val}')"
    if pdf_val is None:
        return f"Razón Social: no encontrada en PDF (maestro tiene '{master_val}')"
    if master_val == pdf_val:
        return None
    ratio = SequenceMatcher(None, master_val, pdf_val).ratio()
    if ratio >= VENDOR_NAME_SIMILARITY_THRESHOLD:
        return f"Razón Social: diferencia menor: '{master_val}' vs '{pdf_val}' (posible abreviación)"
    return f"Razón Social: no coincide: maestro '{master_val}', PDF '{pdf_val}'"


def _compare_exact(label: str, master_val, pdf_val) -> str | None:
    if master_val is None and pdf_val is None:
        return None
    if master_val is None:
        return f"{label}: falta en maestro (PDF tiene '{pdf_val}')"
    if pdf_val is None:
        return f"{label}: no encontrado en PDF (maestro tiene '{master_val}')"
    if str(master_val) != str(pdf_val):
        return f"{label}: maestro '{master_val}', PDF '{pdf_val}'"
    return None


def _label(field: str) -> str:
    labels = {
        "invoice_date":   "Fecha",
        "vendor_name":    "Razón Social",
        "net_amount_ars": "Monto Neto ARS",
        "tax_amount_ars": "IVA ARS",
        "currency":       "Moneda",
        "net_amount_usd": "Monto Neto USD",
        "exchange_rate":  "Tipo de Cambio",
        "total_net_ars":  "Total Neto ARS",
        "total_ars":      "Total ARS",
    }
    return labels.get(field, field.replace("_", " ").title())


def _fmt(val) -> str:
    if val is None:
        return "—"
    try:
        return f"{float(val):,.2f}"
    except (ValueError, TypeError):
        return str(val)


def _flagged(issue: str) -> dict:
    return {"status": "FLAGGED", "issues": issue}
