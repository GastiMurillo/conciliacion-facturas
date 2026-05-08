from collections import defaultdict


def match_invoices(
    master_rows: list[dict],
    pdf_results: list[dict],
) -> tuple[list[dict], list[dict]]:
    """Match parsed PDF data to master Excel rows by invoice_number.

    Returns:
        matched:   list of dicts — one per master row, with pdf data attached
        unmatched: list of dicts — PDFs that had no corresponding master row
    """
    # Build PDF lookup: invoice_number → list of pdf result dicts
    pdf_by_number = defaultdict(list)
    for pdf in pdf_results:
        key = pdf.get("invoice_number")
        pdf_by_number[key].append(pdf)

    # Detect duplicate invoice numbers across PDFs
    duplicates = {k: v for k, v in pdf_by_number.items() if len(v) > 1}

    matched_pdf_numbers = set()
    matched = []

    for master in master_rows:
        inv_num = master.get("invoice_number")
        entry = {"master": master, "pdf": None, "pdf_filename": None, "match_type": None}

        if inv_num is None:
            entry["match_type"] = "no_invoice_number"

        elif inv_num in duplicates:
            filenames = [p.get("_filename", "?") for p in duplicates[inv_num]]
            entry["match_type"] = "duplicate_in_pdf"
            entry["pdf"] = duplicates[inv_num][0]
            entry["pdf_filename"] = ", ".join(filenames)
            matched_pdf_numbers.add(inv_num)

        elif inv_num in pdf_by_number:
            pdf = pdf_by_number[inv_num][0]
            entry["match_type"] = "exact"
            entry["pdf"] = pdf
            entry["pdf_filename"] = pdf.get("_filename", "")
            matched_pdf_numbers.add(inv_num)

        else:
            entry["match_type"] = "not_found"

        matched.append(entry)

    # PDFs with no corresponding master row
    unmatched = []
    for inv_num, pdfs in pdf_by_number.items():
        if inv_num not in matched_pdf_numbers:
            for pdf in pdfs:
                unmatched.append({
                    "master": None,
                    "pdf": pdf,
                    "pdf_filename": pdf.get("_filename", ""),
                    "match_type": "no_master_row",
                })

    return matched, unmatched
