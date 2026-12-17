
from decimal import Decimal

from app.database import SessionLocal
from app.models import Invoice, AuditLog


INVOICE_ID = 5


def calculate_rate(amount, taxable_value):

    if amount is None or taxable_value is None:
        return None

    if taxable_value == Decimal("0"):
        return None

    return (
        amount * Decimal("100") / taxable_value
    ).quantize(Decimal("0.01"))


db = SessionLocal()

try:

    invoice = db.get(Invoice, INVOICE_ID)

    if invoice is None:
        raise ValueError("Invoice not found.")

    if len(invoice.line_items) != 1:

        raise ValueError(
            "This backfill only supports exactly one line item."
        )

    item = invoice.line_items[0]

    taxable = item.taxable_value

    if taxable is None:
        taxable = invoice.taxable_value

    changes = {}

    if item.taxable_value is None:
        changes["taxable_value"] = taxable

    if item.cgst_rate is None:
        changes["cgst_rate"] = calculate_rate(
            invoice.cgst_amount,
            taxable
        )

    if item.sgst_rate is None:
        changes["sgst_rate"] = calculate_rate(
            invoice.sgst_amount,
            taxable
        )

    if item.igst_rate is None:
        changes["igst_rate"] = calculate_rate(
            invoice.igst_amount,
            taxable
        )

    if (
        item.total_tax is None
        and all(
            value is not None
            for value in [
                invoice.cgst_amount,
                invoice.sgst_amount,
                invoice.igst_amount
            ]
        )
    ):

        changes["total_tax"] = (
            invoice.cgst_amount
            + invoice.sgst_amount # type: ignore
            + invoice.igst_amount
        )

    # Save each system correction in audit history.
    for field_name, new_value in changes.items():

        old_value = getattr(item, field_name)

        setattr(item, field_name, new_value)

        db.add(
            AuditLog(
                client_id=invoice.client_id,
                actor_user_id=None,
                invoice_id=invoice.id,
                entity_type="invoice_line_item",
                entity_id=item.id,
                action="system_backfill",
                field_name=field_name,
                old_value=(
                    str(old_value)
                    if old_value is not None else None
                ),
                new_value=str(new_value)
            )
        )

    db.commit()

    print("Line item updated successfully!")

    print("Invoice ID:", invoice.id)
    print("Line item ID:", item.id)
    print("Taxable value:", item.taxable_value)
    print("CGST rate:", item.cgst_rate)
    print("SGST rate:", item.sgst_rate)
    print("IGST rate:", item.igst_rate)
    print("Total tax:", item.total_tax)

except Exception:

    db.rollback()
    raise

finally:

    db.close()
