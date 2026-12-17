
from decimal import Decimal

ZERO = Decimal("0.00")
CENT = Decimal("0.01")

# Initial application policy:
# Differences up to 1 paise pass.
# Differences up to 50 paise are flagged as rounding warnings.
# Larger differences are errors.
ROUNDING_TOLERANCE = Decimal("0.50")


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def to_decimal(value):

    if value is None:
        return None

    return Decimal(str(value))


def create_finding(
    rule_code: str,
    passed: bool,
    message: str,
    severity: str = "error",
    details: dict | None = None
) -> dict:

    return {
        "rule_code": rule_code,
        "severity": severity,
        "passed": passed,
        "message": message,
        "details": details or {}
    }


def compare_amounts(
    actual: Decimal,
    expected: Decimal,
    rule_code: str,
    description: str
) -> dict:

    difference = abs(actual - expected)

    details = {
        "actual": str(actual),
        "expected": str(expected),
        "difference": str(difference)
    }

    if difference <= CENT:

        return create_finding(
            rule_code=rule_code,
            passed=True,
            message=f"{description} is correct.",
            details=details
        )

    if difference <= ROUNDING_TOLERANCE:

        return create_finding(
            rule_code=rule_code,
            passed=False,
            severity="warning",
            message=(
                f"{description} differs by "
                f"₹{difference}. The difference is "
                "within the configured rounding tolerance; "
                "please review."
            ),
            details=details
        )

    return create_finding(
        rule_code=rule_code,
        passed=False,
        severity="error",
        message=(
            f"{description} mismatch. "
            f"Expected ₹{expected}, "
            f"but found ₹{actual}. "
            f"Difference: ₹{difference}."
        ),
        details=details
    )


# ==========================================
# 1. VALIDATE NEGATIVE HEADER AMOUNTS
# ==========================================

def validate_header_amounts(invoice) -> list[dict]:

    results = []

    monetary_fields = {
        "taxable_value": invoice.taxable_value,
        "cgst_amount": invoice.cgst_amount,
        "sgst_amount": invoice.sgst_amount,
        "igst_amount": invoice.igst_amount,
        "cess_amount": invoice.cess_amount,
        "total_amount": invoice.total_amount
    }

    for field_name, raw_value in monetary_fields.items():

        if raw_value is None:
            continue

        value = to_decimal(raw_value)

        results.append(
            create_finding(
                rule_code=(
                    f"NEGATIVE_{field_name.upper()}"
                ),
                passed=value >= ZERO, # type: ignore
                message=(
                    f"{field_name} is non-negative."
                    if value >= ZERO # type: ignore
                    else (
                        f"{field_name} cannot be negative. "
                        f"Found ₹{value}."
                    )
                ),
                details={
                    "field": field_name,
                    "value": str(value)
                }
            )
        )

    return results


# ==========================================
# 2. VALIDATE INVOICE TOTAL
# ==========================================

def validate_invoice_total(invoice) -> list[dict]:

    results = []

    taxable = to_decimal(invoice.taxable_value)

    cgst = to_decimal(invoice.cgst_amount)

    sgst = to_decimal(invoice.sgst_amount)

    igst = to_decimal(invoice.igst_amount)

    cess = to_decimal(invoice.cess_amount)

    actual_total = to_decimal(invoice.total_amount)

    # Check required fields.
    if taxable is None or actual_total is None:

        results.append(
            create_finding(
                rule_code="INVOICE_TOTAL_FIELDS_MISSING",
                passed=False,
                severity="warning",
                message=(
                    "Taxable value or invoice total is missing. "
                    "Invoice arithmetic cannot be completed."
                )
            )
        )

        return results

    tax_components = [cgst, sgst, igst, cess]

    if any(value is None for value in tax_components):

        results.append(
            create_finding(
                rule_code="TAX_COMPONENTS_INCOMPLETE",
                passed=False,
                severity="warning",
                message=(
                    "One or more tax components are missing. "
                    "The invoice total cannot be independently "
                    "verified."
                )
            )
        )

        return results

    # All values are Decimal.
    expected_total = (
        taxable
        + cgst # type: ignore
        + sgst
        + igst
        + cess
    )

    results.append(
        compare_amounts(
            actual=actual_total,
            expected=expected_total,
            rule_code="INVOICE_TOTAL_ARITHMETIC",
            description="Invoice total"
        )
    )

    return results


# ==========================================
# 3. VALIDATE QUANTITY x UNIT PRICE
# ==========================================

def validate_line_item_amounts(invoice) -> list[dict]:

    results = []

    if not invoice.line_items:

        return [
            create_finding(
                rule_code="LINE_ITEMS_NOT_AVAILABLE",
                passed=False,
                severity="warning",
                message=(
                    "No line items are available. "
                    "Line-item arithmetic cannot be checked."
                )
            )
        ]

    for item in invoice.line_items:

        item_id = getattr(item, "id", None)

        quantity = to_decimal(item.quantity)

        unit_price = to_decimal(item.unit_price)

        taxable = to_decimal(item.taxable_value)

        item_reference = (
            item_id if item_id is not None else "unsaved"
        )

        # Check negative values.
        for field_name, value in [
            ("quantity", quantity),
            ("unit_price", unit_price),
            ("taxable_value", taxable)
        ]:

            if value is None:
                continue

            results.append(
                create_finding(
                    rule_code="LINE_ITEM_NEGATIVE_VALUE",
                    passed=value >= ZERO,
                    message=(
                        f"Line item {item_reference}: "
                        f"{field_name} is non-negative."
                        if value >= ZERO
                        else (
                            f"Line item {item_reference}: "
                            f"{field_name} cannot be negative."
                        )
                    ),
                    details={
                        "line_item_id": item_id,
                        "field": field_name,
                        "value": str(value)
                    }
                )
            )

        # Missing values prevent multiplication check.
        if (
            quantity is None
            or unit_price is None
            or taxable is None
        ):

            results.append(
                create_finding(
                    rule_code="LINE_ITEM_FIELDS_MISSING",
                    passed=False,
                    severity="warning",
                    message=(
                        f"Line item {item_reference} is missing "
                        "quantity, unit price or taxable value. "
                        "Cannot verify line amount."
                    ),
                    details={
                        "line_item_id": item_id
                    }
                )
            )

            continue

        expected_taxable = quantity * unit_price

        results.append(
            compare_amounts(
                actual=taxable,
                expected=expected_taxable,
                rule_code="LINE_ITEM_AMOUNT",
                description=(
                    f"Line item {item_reference} amount"
                )
            )
        )

    return results


# ==========================================
# 4. VALIDATE LINE ITEMS AGAINST HEADER
# ==========================================

def validate_line_item_total(invoice) -> list[dict]:

    results = []

    if not invoice.line_items:

        return []

    header_taxable = to_decimal(
        invoice.taxable_value
    )

    if header_taxable is None:

        return [
            create_finding(
                rule_code="HEADER_TAXABLE_VALUE_MISSING",
                passed=False,
                severity="warning",
                message=(
                    "Invoice taxable value is missing. "
                    "Cannot compare it against line items."
                )
            )
        ]

    line_values = [
        to_decimal(item.taxable_value)
        for item in invoice.line_items
    ]

    if any(value is None for value in line_values):

        return [
            create_finding(
                rule_code="LINE_TOTAL_COMPARISON_INCOMPLETE",
                passed=False,
                severity="warning",
                message=(
                    "Some line items have no taxable value. "
                    "Cannot compare the complete line-item "
                    "sum against the invoice header."
                )
            )
        ]

    calculated_line_total = sum(
        line_values, # type: ignore
        ZERO
    ) # type: ignore

    results.append(
        compare_amounts(
            actual=calculated_line_total,
            expected=header_taxable,
            rule_code="LINE_ITEMS_HEADER_TAXABLE",
            description=(
                "Sum of line-item taxable values"
            )
        )
    )

    return results


# ==========================================
# 5. VALIDATE LINE-ITEM TAX
# ==========================================

def validate_line_item_tax(invoice) -> list[dict]:

    results = []

    for item in invoice.line_items:

        taxable = to_decimal(item.taxable_value)

        cgst_rate = to_decimal(item.cgst_rate)

        sgst_rate = to_decimal(item.sgst_rate)

        igst_rate = to_decimal(item.igst_rate)

        total_tax = to_decimal(item.total_tax)

        item_id = getattr(item, "id", None)

        if taxable is None or total_tax is None:

            results.append(
                create_finding(
                    rule_code="LINE_ITEM_TAX_MISSING",
                    passed=False,
                    severity="warning",
                    message=(
                        f"Line item {item_id} is missing taxable "
                        "value or total tax."
                    )
                )
            )

            continue

        rates = [
            cgst_rate,
            sgst_rate,
            igst_rate
        ]

        if any(rate is None for rate in rates):

            results.append(
                create_finding(
                    rule_code="LINE_ITEM_TAX_RATES_MISSING",
                    passed=False,
                    severity="warning",
                    message=(
                        f"Line item {item_id} has incomplete "
                        "tax rates. Tax arithmetic cannot "
                        "be fully verified."
                    )
                )
            )

            continue

        total_rate = sum(
            rates, # type: ignore
            ZERO
        ) # type: ignore

        expected_tax = (
            taxable * total_rate / Decimal("100")
        )

        expected_tax = expected_tax.quantize(CENT)

        results.append(
            compare_amounts(
                actual=total_tax,
                expected=expected_tax,
                rule_code="LINE_ITEM_TAX_ARITHMETIC",
                description=(
                    f"Line item {item_id} tax amount"
                )
            )
        )

    return results


# ==========================================
# MAIN ARITHMETIC VALIDATOR
# ==========================================

def validate_invoice_arithmetic(invoice) -> list[dict]:

    results = []

    results.extend(
        validate_header_amounts(invoice)
    )

    results.extend(
        validate_invoice_total(invoice)
    )

    results.extend(
        validate_line_item_amounts(invoice)
    )

    results.extend(
        validate_line_item_total(invoice)
    )

    results.extend(
        validate_line_item_tax(invoice)
    )

    return results
