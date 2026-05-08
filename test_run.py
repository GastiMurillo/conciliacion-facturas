"""
Quick end-to-end test script.

Usage:
    python test_run.py <excel_file> <pdf_file_or_folder> [--no-gpt]

Examples:
    python test_run.py maestro.xlsx facturas/
    python test_run.py maestro.xlsx facturas/factura_001.pdf
    python test_run.py maestro.xlsx facturas/ --no-gpt   # skip GPT, test Excel reading only

The script prints a summary to stdout and writes the result to test_output.xlsx.
"""

import io
import os
import sys

# Force UTF-8 output so Unicode characters don't crash on Windows cp1252 consoles.
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from dotenv import load_dotenv
load_dotenv()


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)

    excel_path = args[0]
    pdf_arg    = args[1]
    skip_gpt   = "--no-gpt" in args

    if not os.path.exists(excel_path):
        print(f"[ERROR] Excel file not found: {excel_path}")
        sys.exit(1)

    # Collect PDF paths
    if os.path.isdir(pdf_arg):
        pdf_paths = sorted([
            os.path.join(pdf_arg, f)
            for f in os.listdir(pdf_arg)
            if f.lower().endswith(".pdf")
        ])
    elif os.path.isfile(pdf_arg) and pdf_arg.lower().endswith(".pdf"):
        pdf_paths = [pdf_arg]
    else:
        print(f"[ERROR] Second argument must be a PDF file or folder: {pdf_arg}")
        sys.exit(1)

    if not pdf_paths:
        if skip_gpt:
            print("[WARN] No PDF files found — testing Excel read only.\n")
        else:
            print("[ERROR] No PDF files found.")
            sys.exit(1)

    print(f"\n=== TEST RUN ===")
    print(f"Excel : {excel_path}")
    print(f"PDFs  : {len(pdf_paths)} file(s)")
    print(f"GPT   : {'DISABLED (--no-gpt)' if skip_gpt else 'ENABLED'}")
    print()

    # --- Step 1: Read Excel ---
    from reconciler.excel_reader import read_master, ExcelReadError
    print("→ Reading Excel master...")
    try:
        master_rows = read_master(excel_path)
    except ExcelReadError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)
    print(f"  {len(master_rows)} rows loaded.")
    for r in master_rows[:3]:
        print(f"  Row {r.get('_row_index')}: "
              f"#{r.get('invoice_number')} | {r.get('vendor_name')} | "
              f"{r.get('currency')} | TC={r.get('exchange_rate')} | "
              f"Total ARS={r.get('total_ars')}")
    if len(master_rows) > 3:
        print(f"  ... ({len(master_rows) - 3} more rows)")
    print()

    # --- Step 2: Extract + parse PDFs ---
    from reconciler.pdf_extractor import extract_text, PDFExtractionError
    from reconciler.gpt_parser import parse_invoice_fields
    from reconciler.calculator import derive_amounts

    pdf_results = []
    for pdf_path in pdf_paths:
        filename = os.path.basename(pdf_path)
        print(f"→ Processing PDF: {filename}")

        try:
            raw_text = extract_text(pdf_path)
            print(f"  Extracted {len(raw_text)} characters of text.")
        except PDFExtractionError as e:
            print(f"  [ERROR] {e}")
            pdf_results.append({
                "_filename": filename,
                "_parse_confidence": "failed",
                "_failure_reason": str(e),
            })
            continue

        if skip_gpt:
            print("  GPT skipped (--no-gpt). Showing raw text excerpt:")
            print("  " + raw_text[:500].replace("\n", "\n  "))
            print()
            continue

        if not os.environ.get("OPENAI_API_KEY"):
            print("  [SKIP] OPENAI_API_KEY not set. Use --no-gpt to test without it.")
            continue

        parsed = parse_invoice_fields(raw_text, filename)
        parsed["_filename"] = filename
        parsed = derive_amounts(parsed)

        print(f"  Confidence : {parsed.get('_parse_confidence')}")
        print(f"  Invoice #  : {parsed.get('invoice_number')}")
        print(f"  Date       : {parsed.get('invoice_date')}")
        print(f"  Vendor     : {parsed.get('vendor_name')}")
        print(f"  Currency   : {parsed.get('currency')}")
        print(f"  Net doc    : {parsed.get('net_amount_doc')}")
        print(f"  Total doc  : {parsed.get('total_doc')}")
        print(f"  TC         : {parsed.get('exchange_rate')}")
        print(f"  Net ARS    : {parsed.get('net_amount_ars')}")
        print(f"  IVA ARS    : {parsed.get('tax_amount_ars')}")
        print(f"  Net USD    : {parsed.get('net_amount_usd')}")
        print(f"  Total ARS  : {parsed.get('total_ars')}")
        if parsed.get("_failure_reason"):
            print(f"  [WARN] {parsed['_failure_reason']}")
        print()
        pdf_results.append(parsed)

    if skip_gpt or not pdf_results:
        print("=== Excel read OK. Run without --no-gpt to test full pipeline. ===")
        return

    # --- Step 3: Match + Compare ---
    from reconciler.matcher import match_invoices
    from reconciler.comparator import compare

    print("→ Matching and comparing...")
    matched, unmatched = match_invoices(master_rows, pdf_results)

    all_results = []
    for entry in matched + unmatched:
        master      = entry.get("master") or {}
        pdf         = entry.get("pdf") or {}
        match_type  = entry.get("match_type", "not_found")
        pdf_filename = entry.get("pdf_filename", "")

        from config import EXCEL_COLUMN_MAP
        comparison = compare(master, pdf if pdf else None, match_type)
        row = {field: master.get(field) for field in EXCEL_COLUMN_MAP.values()}
        row["status"]       = comparison["status"]
        row["issues"]       = comparison["issues"]
        row["invoice_file"] = pdf_filename
        row["_row_index"]   = master.get("_row_index")
        all_results.append(row)

    # --- Step 4: Report ---
    from reconciler.report_writer import write_report
    output_path = "test_output.xlsx"
    write_report(all_results, excel_path, output_path)

    ok_count      = sum(1 for r in all_results if r.get("status") == "OK")
    flagged_count = sum(1 for r in all_results if r.get("status") == "FLAGGED")

    print(f"\n=== RESULTS ===")
    print(f"  OK       : {ok_count}")
    print(f"  FLAGGED  : {flagged_count}")
    print(f"  Output   : {os.path.abspath(output_path)}")

    for r in all_results:
        if r.get("status") == "FLAGGED":
            print(f"\n  ⚑ Row {r.get('_row_index')} — #{r.get('invoice_number')} {r.get('vendor_name')}")
            print(f"    {r.get('issues')}")


if __name__ == "__main__":
    main()
