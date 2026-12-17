
import argparse
import csv
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.services.ocr_service import extract_document_text
from app.services.pdf_extractor import extract_invoice_data_from_text


BASE_DIR = Path(__file__).resolve().parents[1]

MANIFEST_FILE = BASE_DIR / "sample_data" / "manifest.csv"
REPORT_DIR = BASE_DIR / "reports"

FIELDS = [
    "supplier_name",
    "supplier_gstin",
    "recipient_gstin",
    "invoice_number",
    "invoice_date",
    "place_of_supply_state_code",
    "taxable_value",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
    "description",
    "hsn_sac",
    "quantity",
    "unit_price",
]

DECIMAL_FIELDS = {
    "taxable_value",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
    "quantity",
    "unit_price",
}

MONEY_FIELDS = {
    "taxable_value",
    "cgst_amount",
    "sgst_amount",
    "igst_amount",
    "cess_amount",
    "total_amount",
    "unit_price",
}


def normalize_value(field: str, value) -> str:
    """Normalize values before comparing expected and extracted data."""

    if value is None:
        return ""

    if isinstance(value, (date, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()

    raw = str(value).strip()

    if not raw:
        return ""

    if field == "invoice_date":
        for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue

        return f"INVALID_DATE:{raw}"

    if field in DECIMAL_FIELDS:
        cleaned = (
            raw.replace(",", "")
            .replace("₹", "")
            .replace("INR", "")
            .strip()
        )

        try:
            number = Decimal(cleaned)

            precision = (
                Decimal("0.01")
                if field in MONEY_FIELDS
                else Decimal("0.001")
            )

            return format(number.quantize(precision), "f")

        except (InvalidOperation, ValueError):
            return f"INVALID_NUMBER:{raw}"

    # Ignore case and repeated whitespace for text comparisons.
    return " ".join(raw.split()).casefold()


def load_manifest():
    with MANIFEST_FILE.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        return list(csv.DictReader(file))


def evaluate_source(rows, source):
    folder = "pdfs" if source == "pdf" else "images"
    filename_field = "pdf_filename" if source == "pdf" else "image_filename"

    summary = defaultdict(lambda: {"correct": 0, "tested": 0})
    failures = []
    extraction_errors = 0

    for index, row in enumerate(rows, start=1):
        document_id = row["document_id"]
        filename = row[filename_field]

        file_path = BASE_DIR / "sample_data" / folder / filename

        extraction_method = ""
        extraction_error = ""
        extracted = None

        try:
            if not file_path.is_file():
                raise FileNotFoundError(f"Missing file: {file_path}")

            raw_text, extraction_method = extract_document_text(
                file_path
            )

            extracted = extract_invoice_data_from_text(raw_text)

        except Exception as exc:
            extraction_errors += 1
            extraction_error = f"{type(exc).__name__}: {exc}"

        for field in FIELDS:
            expected = row.get(field, "")

            # Empty ground-truth fields are excluded from accuracy.
            if expected is None or not expected.strip():
                continue

            actual = (
                getattr(extracted, field, None)
                if extracted is not None
                else None
            )

            expected_normalized = normalize_value(field, expected)
            actual_normalized = normalize_value(field, actual)

            summary[field]["tested"] += 1

            if expected_normalized == actual_normalized:
                summary[field]["correct"] += 1
            else:
                failures.append({
                    "source": source,
                    "document_id": document_id,
                    "filename": filename,
                    "field": field,
                    "expected": expected,
                    "actual": str(actual) if actual is not None else "",
                    "extraction_method": extraction_method,
                    "extraction_error": extraction_error,
                })

        if index % 25 == 0:
            print(f"{source.upper()}: processed {index}/{len(rows)} documents")

    return summary, failures, extraction_errors


def save_reports(results, all_failures):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    summary_path = REPORT_DIR / "extraction_accuracy_summary.csv"
    failure_path = REPORT_DIR / "extraction_accuracy_failures.csv"

    with summary_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "source",
                "field",
                "correct",
                "tested",
                "incorrect",
                "accuracy_percent",
            ]
        )
        writer.writeheader()

        for source, field_results in results.items():
            for field in FIELDS:
                item = field_results.get(
                    field,
                    {"correct": 0, "tested": 0}
                )

                correct = item["correct"]
                tested = item["tested"]
                incorrect = tested - correct

                accuracy = (
                    correct / tested * 100
                    if tested else 0
                )

                writer.writerow({
                    "source": source,
                    "field": field,
                    "correct": correct,
                    "tested": tested,
                    "incorrect": incorrect,
                    "accuracy_percent": round(accuracy, 2),
                })

    with failure_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:
        fieldnames = [
            "source",
            "document_id",
            "filename",
            "field",
            "expected",
            "actual",
            "extraction_method",
            "extraction_error",
        ]

        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_failures)

    print("\nReports saved:")
    print(summary_path)
    print(failure_path)


def print_summary(results, extraction_error_counts):
    for source, field_results in results.items():

        print(f"\n{'=' * 65}")
        print(f"{source.upper()} EXTRACTION ACCURACY")
        print(f"{'=' * 65}")

        print(
            f"{'Field':30} {'Correct':>9} {'Tested':>9} {'Accuracy':>12}"
        )

        for field in FIELDS:
            item = field_results.get(
                field,
                {"correct": 0, "tested": 0}
            )

            correct = item["correct"]
            tested = item["tested"]

            accuracy = correct / tested * 100 if tested else 0

            print(
                f"{field:30} {correct:>9} {tested:>9} {accuracy:>11.2f}%"
            )

        print(
            f"\nDocument extraction errors: "
            f"{extraction_error_counts[source]}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Measure GST invoice field-level extraction accuracy."
    )

    parser.add_argument(
        "--format",
        choices=["pdf", "image", "both"],
        default="pdf",
        help="Choose PDF, image or both."
    )

    args = parser.parse_args()

    if not MANIFEST_FILE.is_file():
        raise FileNotFoundError(
            f"Manifest not found: {MANIFEST_FILE}"
        )

    rows = load_manifest()

    print(f"Loaded {len(rows)} ground-truth invoice records.")

    sources = (
        ["pdf", "image"]
        if args.format == "both"
        else [args.format]
    )

    results = {}
    failures = []
    extraction_error_counts = {}

    for source in sources:
        print(f"\nStarting {source.upper()} evaluation...")

        summary, source_failures, extraction_errors = evaluate_source(
            rows,
            source
        )

        results[source] = summary
        failures.extend(source_failures)
        extraction_error_counts[source] = extraction_errors

    print_summary(results, extraction_error_counts)
    save_reports(results, failures)


if __name__ == "__main__":
    main()
