
from pathlib import Path

from app.services.ocr_service import extract_document_text


BASE_DIR = Path(__file__).resolve().parents[1]

test_files = [
    BASE_DIR / "storage" / "ocr_test_image.png",
    BASE_DIR / "storage" / "sample_invoice.pdf",
]

for file_path in test_files:

    print("\n" + "=" * 50)
    print(f"Testing: {file_path.name}")

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    text, method = extract_document_text(file_path)

    print(f"Extraction method: {method}")
    print("\nExtracted text:")
    print(text)

    normalized_text = " ".join(text.upper().split())

    assert "SAMPLE COMPONENTS PVT LTD" in normalized_text, (
        "Supplier name was not recognized."
    )

    assert "SC/2026-27/001" in normalized_text, (
        "Invoice number was not recognized."
    )

    assert "10000.00" in normalized_text, (
        "Taxable value was not recognized."
    )

    assert "11800.00" in normalized_text, (
        "Invoice total was not recognized."
    )

    if file_path.suffix == ".png":
        assert method == "tesseract_ocr"

    else:
        assert method == "pdf_text"

    print("\nTEST PASSED")

print("\nAll OCR tests passed successfully!")
