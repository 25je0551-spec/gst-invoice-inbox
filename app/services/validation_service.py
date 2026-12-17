
from sqlalchemy import delete
from sqlalchemy.orm import Session
from app.services.supply_validator import (
    validate_invoice_supply
)
from app.models import Invoice, ValidationResult
from app.services.arithmetic_validator import (
    validate_invoice_arithmetic
)
from app.services.gstin_validator import validate_gstin
from app.services.duplicate_validator import (
    validate_duplicate_invoice
)

def validate_and_store_invoice(
    db: Session,
    invoice: Invoice
) -> list[ValidationResult]:
    """
    Run GSTIN validation and store the results.

    Supplier GSTIN is required for this invoice workflow.
    Recipient GSTIN is checked only when provided.

    Existing validation results are replaced so that
    revalidation does not create duplicate records.
    """

    # Remove previous validation results.
    # This function will eventually run all invoice rules.
    db.execute(
        delete(ValidationResult).where(
            ValidationResult.invoice_id == invoice.id
        )
    )

    gstin_fields = [
        {
            "field": "supplier_gstin",
            "label": "Supplier GSTIN",
            "value": invoice.supplier_gstin,
            "required": True
        },
        {
            "field": "recipient_gstin",
            "label": "Recipient GSTIN",
            "value": invoice.recipient_gstin,
            "required": False
        }
    ]

    stored_results = []

    for field in gstin_fields:

        raw_gstin = field["value"]

        # Recipient GSTIN can be absent.
        if not field["required"] and not raw_gstin:
            continue

        findings = validate_gstin(raw_gstin)

        for finding in findings:

            details = {
                **finding.get("details", {}),
                "field": field["field"],
                "extracted_value": raw_gstin
            }

            result = ValidationResult(

                invoice_id=invoice.id,

                rule_code=(
                    f"{field['field'].upper()}_"
                    f"{finding['rule_code'].removeprefix('GSTIN_')}"
                ),

                severity=finding["severity"],

                passed=finding["passed"],

                message=(
                    f"{field['label']}: "
                    f"{finding['message']}"
                ),

                details=details
            )

            db.add(result)

            stored_results.append(result)

    # --------------------------------------
        # SUPPLY AND TAX SPLIT VALIDATION
        # --------------------------------------
    
        supply_findings = validate_invoice_supply(invoice)
    
        for finding in supply_findings:
    
            result = ValidationResult(
    
                invoice_id=invoice.id,
    
                rule_code=finding["rule_code"],
    
                severity=finding["severity"],
    
                passed=finding["passed"],
    
                message=finding["message"],
    
                details=finding["details"]
            )
    
            db.add(result)
    
            stored_results.append(result)

    
    # --------------------------------------
    # INVOICE ARITHMETIC VALIDATION
    # --------------------------------------

    arithmetic_findings = validate_invoice_arithmetic(
        invoice
    )

    for finding in arithmetic_findings:

        result = ValidationResult(

            invoice_id=invoice.id,

            rule_code=finding["rule_code"],

            severity=finding["severity"],

            passed=finding["passed"],

            message=finding["message"],

            details=finding["details"]
        )

        db.add(result)

        stored_results.append(result)

    
    # --------------------------------------
    # DUPLICATE INVOICE VALIDATION
    # --------------------------------------

    duplicate_findings = validate_duplicate_invoice(
        db,
        invoice
    )

    for finding in duplicate_findings:

        result = ValidationResult(

            invoice_id=invoice.id,

            rule_code=finding["rule_code"],

            severity=finding["severity"],

            passed=finding["passed"],

            message=finding["message"],

            details=finding["details"]
        )

        db.add(result)

        stored_results.append(result)



    # Failed errors require manual review.
    has_failures = any(
        not result.passed
        for result in stored_results
    )

    if has_failures:
        invoice.review_status = "needs_review"

    else:
        # Passing GSTIN validation does not mean
        # the complete invoice is approved.
        invoice.review_status = "pending"

    db.flush()

    return stored_results


    

