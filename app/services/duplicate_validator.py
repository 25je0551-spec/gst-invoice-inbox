
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Invoice


# ==========================================
# NORMALIZE IDENTIFIERS
# ==========================================

def normalize_identifier(value: str | None) -> str | None:
    """
    Normalize identifiers for duplicate comparison.

    Removes whitespace and converts letters to uppercase.
    Keeps punctuation intact to avoid false matches.
    """

    if not value:
        return None

    return re.sub(
        r"\s+",
        "",
        value
    ).upper()


# ==========================================
# DUPLICATE FINDING
# ==========================================

def create_finding(
    passed: bool,
    message: str,
    severity: str = "error",
    details: dict | None = None
) -> dict:

    return {
        "rule_code": (
            "DUPLICATE_INVOICE_CHECK"
            if passed
            else "DUPLICATE_INVOICE"
        ),
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details or {}
    }


# ==========================================
# MAIN DUPLICATE VALIDATOR
# ==========================================

def validate_duplicate_invoice(
    db: Session,
    invoice: Invoice
) -> list[dict]:
    """
    Find earlier invoices with the same:

    - Client
    - Financial year
    - Supplier GSTIN
    - Invoice number

    The earliest occurrence is treated as the original.
    """

    if invoice.id is None:

        return [
            create_finding(
                passed=False,
                severity="warning",
                message=(
                    "Invoice must be saved before "
                    "duplicate detection can run."
                )
            )
        ]

    supplier_gstin = normalize_identifier(
        invoice.supplier_gstin
    )

    invoice_number = normalize_identifier(
        invoice.invoice_number
    )

    # Cannot reliably identify a duplicate without
    # both identifiers.
    if not supplier_gstin or not invoice_number:

        return [
            create_finding(
                passed=False,
                severity="warning",
                message=(
                    "Duplicate detection could not be completed "
                    "because supplier GSTIN or invoice number "
                    "is missing."
                ),
                details={
                    "supplier_gstin": supplier_gstin,
                    "invoice_number": invoice_number
                }
            )
        ]

    # Search only earlier invoices belonging to
    # the same client and financial year.
    statement = (
        select(
            Invoice.id,
            Invoice.supplier_gstin,
            Invoice.invoice_number
        )
        .where(
            Invoice.client_id == invoice.client_id,
            Invoice.financial_year_id == invoice.financial_year_id,
            Invoice.id < invoice.id,
            Invoice.supplier_gstin.is_not(None),
            Invoice.invoice_number.is_not(None)
        )
        .order_by(Invoice.id)
    )

    previous_invoices = db.execute(
        statement
    ).all()

    matching_ids = []

    # Normalize older records too, because older data
    # may contain whitespace or lowercase characters.
    for previous in previous_invoices:

        previous_gstin = normalize_identifier(
            previous.supplier_gstin
        )

        previous_number = normalize_identifier(
            previous.invoice_number
        )

        if (
            previous_gstin == supplier_gstin
            and previous_number == invoice_number
        ):

            matching_ids.append(previous.id)

    # --------------------------------------
    # DUPLICATE FOUND
    # --------------------------------------

    if matching_ids:

        original_id = matching_ids[0]

        return [
            create_finding(
                passed=False,
                severity="error",
                message=(
                    "Duplicate invoice detected. "
                    f"This invoice matches an earlier invoice "
                    f"(ID: {original_id}) for the same client "
                    "and financial year."
                ),
                details={
                    "current_invoice_id": invoice.id,
                    "original_invoice_id": original_id,
                    "matching_invoice_ids": matching_ids,
                    "client_id": invoice.client_id,
                    "financial_year_id": invoice.financial_year_id,
                    "supplier_gstin": supplier_gstin,
                    "invoice_number": invoice_number
                }
            )
        ]

    # --------------------------------------
    # NO DUPLICATE
    # --------------------------------------

    return [
        create_finding(
            passed=True,
            severity="error",
            message=(
                "No earlier invoice with the same supplier GSTIN "
                "and invoice number was found for this client "
                "and financial year."
            ),
            details={
                "client_id": invoice.client_id,
                "financial_year_id": invoice.financial_year_id,
                "supplier_gstin": supplier_gstin,
                "invoice_number": invoice_number
            }
        )
    ]
