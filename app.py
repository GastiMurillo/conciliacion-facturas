import json
import os
import shutil
import threading
import time

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, send_file

load_dotenv()

if not os.environ.get("OPENAI_API_KEY"):
    raise RuntimeError(
        "OPENAI_API_KEY not found. "
        "Add it to your .env file: OPENAI_API_KEY=sk-..."
    )

from config import API_CALL_DELAY, EXCEL_COLUMN_MAP, EXTRACTION_FIELDS
from reconciler.calculator import derive_amounts
from reconciler.comparator import compare
from reconciler.excel_reader import ExcelReadError, read_master
from reconciler.gpt_parser import parse_invoice_fields
from reconciler.matcher import match_invoices
from reconciler.pdf_extractor import PDFExtractionError, extract_text
from reconciler.report_writer import write_report

app = Flask(__name__)

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR  = os.path.join(BASE_DIR, "uploads")
MASTER_DIR  = os.path.join(UPLOAD_DIR, "master")
PDFS_DIR    = os.path.join(UPLOAD_DIR, "pdfs")
RESULTS_DIR = os.path.join(UPLOAD_DIR, "results")
RESULT_FILE = os.path.join(RESULTS_DIR, "reconciliation_result.xlsx")

# Shared progress state — written by run thread, read by /progress endpoint
_progress = {"step": "idle", "current": 0, "total": 0, "message": ""}
_progress_lock = threading.Lock()


def _set_progress(step, message="", current=0, total=0):
    with _progress_lock:
        _progress.update(step=step, message=message, current=current, total=total)


def _ensure_dirs():
    for d in [MASTER_DIR, PDFS_DIR, RESULTS_DIR]:
        os.makedirs(d, exist_ok=True)


def _reset_dirs():
    for d in [MASTER_DIR, PDFS_DIR, RESULTS_DIR]:
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    master_file = request.files.get("master_file")
    pdf_files   = request.files.getlist("pdf_files")

    if not master_file or master_file.filename == "":
        return jsonify({"error": "No master file provided"}), 400

    ext = os.path.splitext(master_file.filename)[1].lower()
    if ext not in (".xlsx", ".csv"):
        return jsonify({"error": "Master file must be .xlsx or .csv"}), 400

    valid_pdfs = [f for f in pdf_files if f.filename.lower().endswith(".pdf")]
    if not valid_pdfs:
        return jsonify({"error": "No PDF files found in the upload"}), 400

    _reset_dirs()

    master_path = os.path.join(MASTER_DIR, "master" + ext)
    master_file.save(master_path)

    for pdf in valid_pdfs:
        safe_name = os.path.basename(pdf.filename)
        pdf.save(os.path.join(PDFS_DIR, safe_name))

    return jsonify({
        "status": "ready",
        "master": master_file.filename,
        "pdf_count": len(valid_pdfs),
    })


@app.route("/run", methods=["POST"])
def run():
    master_files = [
        f for f in os.listdir(MASTER_DIR)
        if f.lower().endswith((".xlsx", ".csv"))
    ]
    if not master_files:
        return jsonify({"error": "No master file found. Upload files first."}), 400

    pdf_files = sorted([
        f for f in os.listdir(PDFS_DIR) if f.lower().endswith(".pdf")
    ])
    if not pdf_files:
        return jsonify({"error": "No PDF files found. Upload files first."}), 400

    _set_progress("starting", "Iniciando reconciliación...")

    thread = threading.Thread(
        target=_run_pipeline,
        args=(os.path.join(MASTER_DIR, master_files[0]), pdf_files),
        daemon=True,
    )
    thread.start()

    return jsonify({"status": "started"})


@app.route("/progress")
def progress():
    with _progress_lock:
        return jsonify(dict(_progress))


@app.route("/download")
def download():
    if not os.path.exists(RESULT_FILE):
        return jsonify({"error": "Result file not ready"}), 404
    return send_file(
        os.path.abspath(RESULT_FILE),
        as_attachment=True,
        download_name="reconciliation_result.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _run_pipeline(master_path: str, pdf_filenames: list[str]):
    try:
        # Step 1 — Read master Excel
        _set_progress("reading_excel", "Leyendo archivo maestro...")
        try:
            master_rows = read_master(master_path)
        except ExcelReadError as e:
            _set_progress("error", str(e))
            return

        total_pdfs = len(pdf_filenames)

        # Steps 2+3 — Extract text and parse fields for each PDF
        pdf_results = []
        for i, filename in enumerate(pdf_filenames, start=1):
            _set_progress(
                "extracting",
                f"Extrayendo texto del PDF {i}/{total_pdfs}: {filename}",
                current=i,
                total=total_pdfs,
            )
            pdf_path = os.path.join(PDFS_DIR, filename)
            try:
                raw_text = extract_text(pdf_path)
            except PDFExtractionError as e:
                pdf_results.append(_failed_pdf_result(filename, str(e)))
                continue

            _set_progress(
                "parsing",
                f"Interpretando factura {i}/{total_pdfs}: {filename}",
                current=i,
                total=total_pdfs,
            )
            parsed = parse_invoice_fields(raw_text, filename)
            parsed["_filename"] = filename

            # Step 2b — Derive ARS/USD amounts from raw extracted values
            parsed = derive_amounts(parsed)

            pdf_results.append(parsed)

            if i < total_pdfs:
                time.sleep(API_CALL_DELAY)

        # Step 4 — Match
        _set_progress("matching", "Emparejando facturas con el archivo maestro...")
        matched, unmatched = match_invoices(master_rows, pdf_results)

        # Step 5 — Compare
        _set_progress("comparing", "Comparando campos...")
        all_results = []

        for entry in matched + unmatched:
            all_results.append(_build_result_row(entry))

        # Step 6 — Write report
        _set_progress("writing", "Generando reporte Excel...")
        write_report(all_results, master_path, RESULT_FILE)

        flagged_count = sum(1 for r in all_results if r.get("status") == "FLAGGED")
        ok_count      = sum(1 for r in all_results if r.get("status") == "OK")
        _set_progress(
            "done",
            f"Completado. {ok_count} OK · {flagged_count} con observaciones",
            current=len(all_results),
            total=len(all_results),
        )

    except Exception as e:
        _set_progress("error", f"Error inesperado: {e}")


def _build_result_row(entry: dict) -> dict:
    master       = entry.get("master") or {}
    pdf          = entry.get("pdf") or {}
    match_type   = entry.get("match_type", "not_found")
    pdf_filename = entry.get("pdf_filename", "")

    comparison = compare(master, pdf if pdf else None, match_type)

    row = {}
    for field in EXCEL_COLUMN_MAP.values():
        row[field] = master.get(field)

    row["status"]       = comparison["status"]
    row["issues"]       = comparison["issues"]
    row["invoice_file"] = pdf_filename
    row["_row_index"]   = master.get("_row_index")

    return row


def _failed_pdf_result(filename: str, reason: str) -> dict:
    result = {field: None for field in EXTRACTION_FIELDS}
    result.update({
        "net_amount_ars": None,
        "tax_amount_ars": None,
        "total_net_ars":  None,
        "total_ars":      None,
        "net_amount_usd": None,
    })
    result["_filename"]          = filename
    result["_parse_confidence"]  = "failed"
    result["_failure_reason"]    = reason
    return result


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    _ensure_dirs()
    app.run(debug=False, threaded=True, host="127.0.0.1", port=5000)
