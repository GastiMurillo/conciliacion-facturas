"""Derive ARS/USD amounts from the raw fields extracted by GPT.

GPT extracts amounts in the DOCUMENT currency (net_amount_doc, total_doc)
plus the exchange rate (exchange_rate). This module converts them into the
fields that the Excel master file contains:

  net_amount_ars  — Neto Gravado × TC                (col E)
  tax_amount_ars  — (Total − Neto) × TC  = IVA ARS   (col F)
  net_amount_usd  — Neto Gravado in USD               (col H)
  exchange_rate   — TC as-is                          (col I)
  total_net_ars   — net_amount_ars + tax_amount_ars   (col J = E+F = total_ars)
  total_ars       — Total Doc × TC                    (col K = H×I)
"""

from reconciler.bna_client import get_bna_venta_rate


def derive_amounts(extracted: dict) -> dict:
    """Add calculated ARS/USD fields to the extracted dict. Returns a new dict."""
    result = dict(extracted)
    currency = extracted.get("currency")
    net_doc  = extracted.get("net_amount_doc")
    total_doc = extracted.get("total_doc")
    tc       = extracted.get("exchange_rate")

    if currency == "USD":
        if tc is not None:
            result["_tc_source"] = "pdf"
        else:
            # TC not in invoice — fetch BNA venta rate for the invoice date.
            invoice_date = extracted.get("invoice_date")
            if invoice_date is not None:
                tc = get_bna_venta_rate(invoice_date)
                if tc is not None:
                    result["exchange_rate"] = tc
                    result["_tc_source"] = "bna"

        net_ars   = _mul(net_doc, tc)
        total_ars = _mul(total_doc, tc)
        tax_ars   = _mul(_sub(total_doc, net_doc), tc)

        result["net_amount_usd"] = net_doc
        result["net_amount_ars"] = net_ars
        result["tax_amount_ars"] = tax_ars
        result["total_ars"]      = total_ars
        result["total_net_ars"]  = total_ars  # J = K by definition (net+tax = total)

    elif currency == "ARS":
        tax_doc = _sub(total_doc, net_doc)

        result["net_amount_ars"] = net_doc
        result["tax_amount_ars"] = tax_doc
        result["total_ars"]      = total_doc
        result["total_net_ars"]  = total_doc
        result["net_amount_usd"] = _div(net_doc, tc)  # None if tc is None

    else:
        # Unknown or missing currency — can't derive amounts.
        result["net_amount_ars"] = None
        result["tax_amount_ars"] = None
        result["total_ars"]      = None
        result["total_net_ars"]  = None
        result["net_amount_usd"] = None

    return result


# --- arithmetic helpers (None-safe, rounded) ---

def _mul(a, b):
    if a is None or b is None:
        return None
    return round(float(a) * float(b), 2)


def _sub(a, b):
    if a is None or b is None:
        return None
    return round(float(a) - float(b), 6)


def _div(a, b):
    if a is None or b is None or float(b) == 0:
        return None
    return round(float(a) / float(b), 6)
