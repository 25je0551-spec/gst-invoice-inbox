
from pathlib import Path

from app.services.ocr_service import extract_document_text
from app.services.llm_extractor import (
    extract_invoice_data_with_groq
)


BASE_DIR = Path(__file__).resolve().parents[1]

PDF_PATH = BASE_DIR / "storage" / "sample_invoice.pdf"


def main():

    print("Reading invoice PDF...")

    raw_text, text_method = extract_document_text(
        PDF_PATH
    )

    print("Text extraction method:", text_method)

    print("\nSending invoice text to Groq...")

    invoice = extract_invoice_data_with_groq(
        raw_text
    )

    print("\nSTRUCTURED EXTRACTION RESULT")

    print(
        invoice.model_dump_json(indent=2)
    )

    # Basic checks
    assert invoice.supplier_name == (
        "Sample Components Pvt Ltd"
    )

    assert invoice.invoice_number == (
        "SC/2026-27/001"
    )

    assert invoice.taxable_value is not None

    assert invoice.total_amount is not None

    assert len(invoice.line_items) >= 1

    print("\nLLM EXTRACTION TEST PASSED")


if __name__ == "__main__":
    main()
