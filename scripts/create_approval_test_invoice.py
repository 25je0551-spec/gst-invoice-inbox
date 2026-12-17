
from pathlib import Path

import pymupdf
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.gstin_validator import (
    calculate_gstin_checksum,
    validate_gstin,
)


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_PATH = BASE_DIR / "storage" / "approval_test_invoice.pdf"

# Generate a unique, checksum-valid synthetic GSTIN.
gstin_base = "09ABCCA9901Z1Z"

supplier_gstin = (
    gstin_base
    + calculate_gstin_checksum(gstin_base)
)

# Verify our generated GSTIN.
findings = validate_gstin(supplier_gstin)

assert all(item["passed"] for item in findings), findings


def generate_invoice():

    pdf = canvas.Canvas(
        str(OUTPUT_PATH),
        pagesize=A4
    )

    pdf.setTitle("Synthetic Approval Test Invoice")

    lines = [
        "TAX INVOICE",
        "Supplier Name: Approval Test Components Pvt Ltd",
        f"Supplier GSTIN: {supplier_gstin}",
        "Invoice Number: SC/2026-27/APPROVAL-001",
        "Invoice Date: 15-12-2026",
        "Place of Supply: 09 - Uttar Pradesh",
        "Description: Industrial Test Components",
        "HSN: 8542",
        "Quantity: 10",
        "Unit Price: 1000.00",
        "Taxable Value: 10000.00",
        "CGST: 900.00",
        "SGST: 900.00",
        "IGST: 0.00",
        "Cess: 0.00",
        "TOTAL AMOUNT: 11800.00",
        "Synthetic invoice for application testing only."
    ]

    y = 800

    for line in lines:

        pdf.setFont("Helvetica", 11)
        pdf.drawString(55, y, line)
        y -= 30

    pdf.save()

    print("Invoice generated successfully!")
    print("File:", OUTPUT_PATH)
    print("Supplier GSTIN:", supplier_gstin)
    print("Invoice Number: SC/2026-27/APPROVAL-001")
    print("All GSTIN structural checks passed.")


if __name__ == "__main__":
    generate_invoice()
