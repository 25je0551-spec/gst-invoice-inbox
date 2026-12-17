
from decimal import Decimal

from app.services.gstin_validator import (
    CURRENT_STATE_CODES,
    LEGACY_STATE_CODES,
)


VALID_STATE_CODES = (
    CURRENT_STATE_CODES | LEGACY_STATE_CODES
)

ZERO = Decimal("0.00")


# ==========================================
# HELPER: CREATE VALIDATION FINDING
# ==========================================

def finding(
    rule_code: str,
    passed: bool,
    message: str,
    severity: str = "error",
    details: dict | None = None,
) -> dict:

    return {
        "rule_code": rule_code,
        "passed": passed,
        "severity": severity,
        "message": message,
        "details": details or {},
    }


def as_decimal(value):
    if value is None:
        return None

    return Decimal(str(value))


# ==========================================
# MAIN SUPPLY AND TAX VALIDATOR
# ==========================================

def validate_invoice_supply(invoice) -> list[dict]:

    results = []

    supplier_gstin = invoice.supplier_gstin

    place_code = invoice.place_of_supply_state_code

    # --------------------------------------
    # 1. VALIDATE PLACE OF SUPPLY
    # --------------------------------------

    if not place_code:

        results.append(
            finding(
                rule_code="PLACE_OF_SUPPLY_MISSING",
                passed=False,
                severity="warning",
                message=(
                    "Place of supply is missing. "
                    "The nature of supply cannot be "
                    "determined reliably."
                ),
            )
        )

        return results

    place_code = str(place_code).strip()

    if (
        len(place_code) != 2
        or not place_code.isdigit()
        or place_code not in VALID_STATE_CODES
    ):

        results.append(
            finding(
                rule_code="PLACE_OF_SUPPLY_INVALID",
                passed=False,
                message=(
                    f"Invalid place-of-supply state code: "
                    f"{place_code}."
                ),
                details={
                    "place_of_supply_state_code": place_code
                },
            )
        )

        return results

    # --------------------------------------
    # 2. GET SUPPLIER STATE CODE
    # --------------------------------------

    if (
        not supplier_gstin
        or len(supplier_gstin) != 15
        or not supplier_gstin[:2].isdigit()
    ):

        results.append(
            finding(
                rule_code="SUPPLIER_STATE_UNAVAILABLE",
                passed=False,
                severity="warning",
                message=(
                    "Supplier GSTIN does not provide "
                    "a usable state code. Supply nature "
                    "cannot be determined."
                ),
            )
        )

        return results

    supplier_state = supplier_gstin[:2]

    if supplier_state not in VALID_STATE_CODES:

        results.append(
            finding(
                rule_code="SUPPLIER_STATE_UNRECOGNIZED",
                passed=False,
                severity="warning",
                message=(
                    f"Supplier GSTIN contains an "
                    f"unrecognized state code: {supplier_state}."
                ),
            )
        )

        return results

    # --------------------------------------
    # 3. DETERMINE NATURE OF SUPPLY
    # --------------------------------------

    is_intra_state = (
        supplier_state == place_code
    )

    if is_intra_state:

        supply_type = "INTRA_STATE"

        results.append(
            finding(
                rule_code="SUPPLY_NATURE",
                passed=True,
                message=(
                    "Supplier state and place of supply "
                    f"both match ({supplier_state}). "
                    "Supply is classified as intra-State."
                ),
                details={
                    "supplier_state": supplier_state,
                    "place_of_supply": place_code,
                    "supply_type": supply_type,
                },
            )
        )

    else:

        supply_type = "INTER_STATE"

        results.append(
            finding(
                rule_code="SUPPLY_NATURE",
                passed=True,
                message=(
                    "Supplier state and place of supply "
                    f"differ ({supplier_state} versus "
                    f"{place_code}). Supply is classified "
                    "as inter-State."
                ),
                details={
                    "supplier_state": supplier_state,
                    "place_of_supply": place_code,
                    "supply_type": supply_type,
                },
            )
        )

    # --------------------------------------
    # 4. GET TAX AMOUNTS
    # --------------------------------------

    cgst = as_decimal(invoice.cgst_amount)

    sgst = as_decimal(invoice.sgst_amount)

    igst = as_decimal(invoice.igst_amount)

    if all(
        value is None
        for value in [cgst, sgst, igst]
    ):

        results.append(
            finding(
                rule_code="TAX_COMPONENTS_MISSING",
                passed=False,
                severity="warning",
                message=(
                    "CGST, SGST and IGST amounts are "
                    "all missing. Tax split cannot be verified."
                ),
            )
        )

        return results

    # Treat an absent component as zero for
    # comparison only, while retaining missing
    # information in the original invoice record.
    cgst_amount = cgst if cgst is not None else ZERO

    sgst_amount = sgst if sgst is not None else ZERO

    igst_amount = igst if igst is not None else ZERO

    # --------------------------------------
    # 5. VALIDATE INTRA-STATE TAX SPLIT
    # --------------------------------------

    if is_intra_state:

        # IGST should not be charged in the
        # ordinary intra-State case.
        if igst_amount > ZERO:

            results.append(
                finding(
                    rule_code="INTRASTATE_IGST_USED",
                    passed=False,
                    message=(
                        "IGST has been charged even though "
                        "the supplier state and place of "
                        "supply are the same."
                    ),
                    details={
                        "cgst_amount": str(cgst_amount),
                        "sgst_amount": str(sgst_amount),
                        "igst_amount": str(igst_amount),
                    },
                )
            )

        # Check equality only when both amounts
        # have actually been extracted.
        if cgst is not None and sgst is not None:

            if cgst != sgst:

                results.append(
                    finding(
                        rule_code="INTRASTATE_CGST_SGST_MISMATCH",
                        passed=False,
                        message=(
                            "CGST and SGST amounts are "
                            "unequal for this ordinary "
                            "intra-State invoice."
                        ),
                        details={
                            "cgst_amount": str(cgst),
                            "sgst_amount": str(sgst),
                            "difference": str(
                                abs(cgst - sgst)
                            ),
                        },
                    )
                )

            else:

                results.append(
                    finding(
                        rule_code="INTRASTATE_CGST_SGST",
                        passed=True,
                        message=(
                            "CGST and SGST amounts are equal."
                        ),
                        details={
                            "cgst_amount": str(cgst),
                            "sgst_amount": str(sgst),
                        },
                    )
                )

        elif cgst is None or sgst is None:

            results.append(
                finding(
                    rule_code="INTRASTATE_TAX_COMPONENT_MISSING",
                    passed=False,
                    severity="warning",
                    message=(
                        "One of the CGST or SGST amounts "
                        "is missing. Verify the extracted values."
                    ),
                )
            )

    # --------------------------------------
    # 6. VALIDATE INTER-STATE TAX SPLIT
    # --------------------------------------

    else:

        if cgst_amount > ZERO or sgst_amount > ZERO:

            results.append(
                finding(
                    rule_code="INTERSTATE_CGST_SGST_USED",
                    passed=False,
                    message=(
                        "CGST or SGST has been charged "
                        "even though this invoice is "
                        "classified as inter-State."
                    ),
                    details={
                        "cgst_amount": str(cgst_amount),
                        "sgst_amount": str(sgst_amount),
                        "igst_amount": str(igst_amount),
                    },
                )
            )

        else:

            results.append(
                finding(
                    rule_code="INTERSTATE_TAX_SPLIT",
                    passed=True,
                    message=(
                        "No CGST or SGST has been charged "
                        "on this inter-State invoice."
                    ),
                    details={
                        "igst_amount": str(igst_amount),
                    },
                )
            )

    return results


