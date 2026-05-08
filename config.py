# =============================================================================
# CONFIGURATION — Edit this file when column names or invoice fields change.
# Nothing else needs to change in the codebase.
# =============================================================================

# --- EXCEL LAYOUT ---
# Row number (0-indexed) that contains the column labels.
# Excel row 5 (1-indexed) = index 4 (0-indexed) in the real master file.
EXCEL_HEADER_ROW = 4

# --- EXCEL COLUMN MAPPING ---
# Keys: column POSITION (0-indexed) in the Excel sheet.
# Values: internal field names used throughout the app.
# Using positions (not header strings) because the real file has multi-row
# headers and two columns share the same label "Monto gravado en $".
EXCEL_COLUMN_MAP = {
    1:  "invoice_date",     # B  — Fecha del comprobante
    2:  "invoice_number",   # C  — Nº de factura
    3:  "vendor_name",      # D  — Razón Social
    4:  "net_amount_ars",   # E  — Monto gravado en $ (I)  = Importe Neto Gravado × TC
    5:  "tax_amount_ars",   # F  — Monto gravado en $ (II) = IVA en ARS (Total ARS − Neto ARS)
    6:  "currency",         # G  — Moneda Doc
    7:  "net_amount_usd",   # H  — Monto gravado usd
    8:  "exchange_rate",    # I  — Tipo de Cambio
    9:  "total_net_ars",    # J  — Monto gravado    VI  = I + II
    10: "total_ars",        # K  — Total en $       VII = IV × V
}

# --- PDF EXTRACTION FIELDS ---
# What GPT extracts directly from each invoice.
# Keys: internal field names. Values: descriptions sent to GPT.
# Derived amounts (net_amount_ars, tax_amount_ars, etc.) are NOT extracted
# by GPT — they are calculated in reconciler/calculator.py.
EXTRACTION_FIELDS = {
    "invoice_number": (
        "Invoice identifier. Two cases:\n"
        "1. ARGENTINE AFIP INVOICE (has 'Punto de Venta' and 'Comp. Nro' fields): "
        "Build the identifier by concatenating Punto de Venta (4-5 digits, zero-padded) "
        "+ Invoice Type letter (A, B, C, E, M, etc.) "
        "+ Comp. Nro (8 digits, zero-padded), WITHOUT separators. "
        "Example: '00002A00000399'.\n"
        "2. FOREIGN / COMMERCIAL INVOICE (no 'Punto de Venta' or 'Comp. Nro' — document is in English "
        "or comes from abroad): use the value printed next to 'Invoice number', 'Invoice No', "
        "'Invoice #', or equivalent label exactly as it appears. "
        "Example: 'INV-COR-PVH-TT-SHA-001'.\n"
        "Never invent or combine values not present in the document."
    ),
    "invoice_date": (
        "Issue date ('Fecha de Emisión'). "
        "Convert any format to YYYY-MM-DD. "
        "For ambiguous purely-numeric dates (XX/XX/XXXX or XX-XX-XXXX), use context clues "
        "(language, vendor country, date labels) to determine the format. "
        "When in doubt, prefer DD/MM/YYYY (Argentine standard)."
    ),
    "vendor_name": (
        "Legal name of the ISSUING company — 'Razón Social' of the EMISOR (seller). "
        "NOT the buyer/recipient/comprador."
    ),
    "currency": (
        "Document currency from the 'Moneda:' section near the amount table. "
        "Return 'USD' for US dollars or 'ARS' for Argentine pesos. "
        "Common labels: 'Dólar Estadounidense' → 'USD', 'Peso Argentino' → 'ARS'."
    ),
    "net_amount_doc": (
        "Net taxable amount BEFORE taxes, in the DOCUMENT currency (not necessarily ARS). "
        "For Argentine AFIP invoices: label is 'Importe Neto Gravado'. "
        "For foreign/commercial invoices that have no separate pre-tax subtotal "
        "(no Argentine IVA, total = net): return the grand total as net_amount_doc. "
        "Return as plain number with dot as decimal separator. No currency symbols."
    ),
    "total_doc": (
        "Grand total INCLUDING all taxes, in the DOCUMENT currency. "
        "Label: 'Importe Total'. "
        "Return as plain number with dot as decimal separator. No currency symbols."
    ),
    "exchange_rate": (
        "Exchange rate (Tipo de Cambio) used to convert the document currency to ARS. "
        "Appears at the bottom of the invoice in text like "
        "'tipo de cambio consignado de 1044.000000'. "
        "Return as a plain number (e.g. 1044.0). "
        "Return null if the invoice is in ARS or if no rate is printed."
    ),
}

# --- FIELD TYPE CATEGORIES ---
# Used by normalizer and comparator to apply correct logic to each field.
AMOUNT_FIELDS = {
    "net_amount_ars", "tax_amount_ars", "net_amount_usd",
    "total_net_ars", "total_ars",
    "net_amount_doc", "total_doc",   # raw extracted; used only inside calculator
    "exchange_rate",                  # numeric — comparator uses RATE_TOLERANCE
}
DATE_FIELDS = {"invoice_date"}

# --- COMPARISON TOLERANCES ---
# ARS amounts deal with millions/billions — 1 peso tolerance for rounding.
ARS_AMOUNT_TOLERANCE  = 1.0
# USD amounts — 1-cent tolerance.
USD_AMOUNT_TOLERANCE  = 0.01
# Exchange rate — 0.5 peso/USD tolerance.
RATE_TOLERANCE        = 0.5

# difflib ratio for vendor name fuzzy match.
VENDOR_NAME_SIMILARITY_THRESHOLD = 0.85

# --- CURRENCY NORMALIZATION ---
CURRENCY_ALIASES = {
    "$":                    "ARS",
    "PESOS":                "ARS",
    "PESO":                 "ARS",
    "ARS":                  "ARS",
    "PESO ARGENTINO":       "ARS",
    "PESOS ARGENTINOS":     "ARS",
    "USD":                  "USD",
    "U$S":                  "USD",
    "US$":                  "USD",
    "DÓLARES":              "USD",
    "DOLARES":              "USD",
    "DOLLAR":               "USD",
    "DOLLARS":              "USD",
    "DÓLAR ESTADOUNIDENSE": "USD",
    "DOLAR ESTADOUNIDENSE": "USD",
}

# --- BNA EXCHANGE RATE API ---
# ArgentinaDatos: historical BNA venta rate by date.
# Endpoint: GET {BNA_API_URL}/{YYYY/MM/DD}
BNA_API_URL = "https://api.argentinadatos.com/v1/cotizaciones/dolares/oficial"

# --- OPENAI SETTINGS ---
API_CALL_DELAY = 0.2
GPT_MODEL      = "gpt-4o"
