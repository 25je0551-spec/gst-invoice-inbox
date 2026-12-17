
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


BASE_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = BASE_DIR / "storage"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "sample_invoice.pdf"


def generate_invoice():

    pdf = canvas.Canvas(
        str(OUTPUT_FILE),
        pagesize=A4
    )

    pdf.setTitle("Synthetic GST Tax Invoice")

    y = 800

    lines = [
        "TAX INVOICE",
        "",
        "Supplier Name: Sample Components Pvt Ltd",
        "Supplier GSTIN: 09ABCDE1234F1ZY",
        "",
        "Invoice Number: SC/2026-27/001",
        "Invoice Date: 11-12-2026",
        "",
        "Place of Supply: 09 - Uttar Pradesh",
        "",
        "Description: Electronic Components",
        "HSN: 8542",
        "Quantity: 10",
        "Unit Price: 1000.00",
        "",
        "Taxable Value: 10000.00",
        "CGST: 900.00",
        "SGST: 900.00",
        "IGST: 0.00",
        "Cess: 0.00",
        "",
        "TOTAL AMOUNT: 11800.00",
        "",
        "This is a synthetic invoice created for testing.",
    ]

    for line in lines:

        pdf.drawString(70, y, line)

        y -= 25

    pdf.save()

    print(f"Sample invoice created: {OUTPUT_FILE}")


if __name__ == "__main__":
    generate_invoice()
