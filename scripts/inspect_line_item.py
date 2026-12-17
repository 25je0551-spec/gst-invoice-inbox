
from app.database import SessionLocal
from app.models import Invoice, InvoiceLineItem

db = SessionLocal()

try:
    item = db.get(InvoiceLineItem, 5)

    if item is None:
        print("Line item 5 not found.")
        raise SystemExit(1)

    invoice = db.get(Invoice, item.invoice_id)

    print("\n========== LINE ITEM DETAILS ==========")

    print("Line Item ID:", item.id)
    print("Invoice ID:", item.invoice_id)
    print("Description:", item.description)
    print("Quantity:", item.quantity)
    print("Unit Price:", item.unit_price)
    print("Taxable Value:", item.taxable_value)
    print("CGST Rate:", item.cgst_rate)
    print("SGST Rate:", item.sgst_rate)
    print("IGST Rate:", item.igst_rate)
    print("Total Tax:", item.total_tax)

    print("\n========== PARENT INVOICE ==========")

    if invoice:
        print("Invoice Number:", invoice.invoice_number)
        print("Extraction Method:", invoice.extraction_method)
        print("Taxable Value:", invoice.taxable_value)
        print("CGST:", invoice.cgst_amount)
        print("SGST:", invoice.sgst_amount)
        print("IGST:", invoice.igst_amount)
        print("Cess:", invoice.cess_amount)
        print("Invoice Total:", invoice.total_amount)

        print("\nRaw Extracted Fields:")

        raw_data = invoice.raw_extracted_data or {}
        print(raw_data.get("fields", {}))

finally:
    db.close()
