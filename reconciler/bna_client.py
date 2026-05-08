"""Client for Banco de la Nación Argentina (BNA) exchange rates.

Uses the ArgentinaDatos API to retrieve the official BNA 'venta' (sell) rate
for a specific date. Results are cached in-memory to avoid duplicate calls
when multiple invoices share the same date within a single run.
"""

from datetime import date

import requests

from config import BNA_API_URL

_cache: dict[date, float | None] = {}

_TIMEOUT_SECONDS = 5


def get_bna_venta_rate(invoice_date: date) -> float | None:
    """Return BNA venta rate for invoice_date, or None if unavailable.

    Caches results so the same date is never fetched twice in one run.
    Returns None on any error (network failure, date not found, bad response).
    """
    if invoice_date in _cache:
        return _cache[invoice_date]

    rate = _fetch(invoice_date)
    _cache[invoice_date] = rate
    return rate


def _fetch(invoice_date: date) -> float | None:
    fecha = invoice_date.strftime("%Y/%m/%d")
    url = f"{BNA_API_URL}/{fecha}"
    try:
        resp = requests.get(url, timeout=_TIMEOUT_SECONDS)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        data = resp.json()
        venta = data.get("venta")
        if venta is None:
            return None
        return float(venta)
    except Exception:
        return None
