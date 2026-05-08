import pdfplumber


class PDFExtractionError(Exception):
    pass


def extract_text(pdf_path: str) -> str:
    """Extract raw text from a digital PDF using pdfplumber.

    Raises PDFExtractionError if the file yields no usable text
    (e.g. image-only PDF, corrupted file).
    """
    try:
        with pdfplumber.open(pdf_path) as pdf:
            pages = []
            for page in pdf.pages:
                text = page.extract_text(x_tolerance=3, y_tolerance=3)
                pages.append(text or "")
            full_text = "\n\n".join(pages).strip()
    except Exception as e:
        raise PDFExtractionError(f"Failed to open or read PDF: {e}")

    if len(full_text) < 50:
        raise PDFExtractionError(
            "Extracted text is too short — the PDF may be image-based or corrupt. "
            "Only digital (non-scanned) PDFs are supported."
        )

    return full_text
