
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.arithmetic_validator import (
    validate_invoice_arithmetic
)


def make_line_item(
    quantity="10",
    unit_price="1000",
    taxable="10000",
    cgst_rate="9",
    sgst_rate="9",
    igst_rate="0",
    total_tax="1800"
):

    return SimpleNamespace(

        id=1,

        description="Electronic Components",

        quantity=(
            Decimal(quantity) if quantity is not None else None
        ),

        unit_price=(
            Decimal(unit_price) if unit_price is not None else None
        ),

        taxable_value=(
            Decimal(taxable) if taxable is not None else None
        ),

        cgst_rate=(
            Decimal(cgst_rate) if cgst_rate is not None else None
        ),

        sgst_rate=(
            Decimal(sgst_rate) if sgst_rate is not None else None
        ),

        igst_rate=(
            Decimal(igst_rate) if igst_rate is not None else None
        ),

        total_tax=(
            Decimal(total_tax) if total_tax is not None else None
        )
    )


def make_invoice(
    taxable="10000",
    cgst="900",
    sgst="900",
    igst="0",
    cess="0",
    total="11800",
    items=None
):

    return SimpleNamespace(

        taxable_value=(
            Decimal(taxable) if taxable is not None else None
        ),

        cgst_amount=(
            Decimal(cgst) if cgst is not None else None
        ),

        sgst_amount=(
            Decimal(sgst) if sgst is not None else None
        ),

        igst_amount=(
            Decimal(igst) if igst is not None else None
        ),

        cess_amount=(
            Decimal(cess) if cess is not None else None
        ),

        total_amount=(
            Decimal(total) if total is not None else None
        ),

        line_items=items if items is not None else [
            make_line_item()
        ]
    )


def get_rule(results, rule_code):

    return next(
        item for item in results
        if item["rule_code"] == rule_code
    )


# ==========================================
# 1. CORRECT INVOICE
# ==========================================

def test_correct_invoice_arithmetic():

    invoice = make_invoice()

    results = validate_invoice_arithmetic(invoice)

    assert get_rule(
        results,
        "INVOICE_TOTAL_ARITHMETIC"
    )["passed"] is True

    assert get_rule(
        results,
        "LINE_ITEM_AMOUNT"
    )["passed"] is True

    assert get_rule(
        results,
        "LINE_ITEMS_HEADER_TAXABLE"
    )["passed"] is True

    assert get_rule(
        results,
        "LINE_ITEM_TAX_ARITHMETIC"
    )["passed"] is True


# ==========================================
# 2. INCORRECT INVOICE TOTAL
# ==========================================

def test_wrong_invoice_total():

    invoice = make_invoice(
        total="11900"
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "INVOICE_TOTAL_ARITHMETIC"
    )

    assert rule["passed"] is False
    assert rule["severity"] == "error"


# ==========================================
# 3. ROUNDING DIFFERENCE
# ==========================================

def test_small_rounding_difference():

    invoice = make_invoice(
        total="11800.30"
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "INVOICE_TOTAL_ARITHMETIC"
    )

    assert rule["passed"] is False
    assert rule["severity"] == "warning"


# ==========================================
# 4. WRONG LINE ITEM AMOUNT
# ==========================================

def test_wrong_line_item_amount():

    item = make_line_item(
        quantity="10",
        unit_price="1000",
        taxable="10500"
    )

    invoice = make_invoice(
        taxable="10500",
        items=[item]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEM_AMOUNT"
    )

    assert rule["passed"] is False


# ==========================================
# 5. LINE ITEMS DON'T MATCH HEADER
# ==========================================

def test_line_items_header_mismatch():

    item = make_line_item(
        taxable="9000"
    )

    invoice = make_invoice(
        taxable="10000",
        total="11800",
        items=[item]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEMS_HEADER_TAXABLE"
    )

    assert rule["passed"] is False


# ==========================================
# 6. NEGATIVE TAXABLE VALUE
# ==========================================

def test_negative_taxable_value():

    invoice = make_invoice(
        taxable="-10000",
        total="-11800"
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "NEGATIVE_TAXABLE_VALUE"
    )

    assert rule["passed"] is False


# ==========================================
# 7. MISSING TAX COMPONENT
# ==========================================

def test_missing_tax_component():

    invoice = make_invoice(
        cgst=None # type: ignore
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "TAX_COMPONENTS_INCOMPLETE"
    )

    assert rule["passed"] is False
    assert rule["severity"] == "warning"


# ==========================================
# 8. NEGATIVE LINE ITEM VALUE
# ==========================================

def test_negative_line_item_quantity():

    item = make_line_item(
        quantity="-10"
    )

    invoice = make_invoice(
        items=[item]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEM_NEGATIVE_VALUE"
    )

    assert rule["passed"] is False


# ==========================================
# 9. WRONG LINE-ITEM TAX
# ==========================================

def test_wrong_line_item_tax():

    item = make_line_item(
        total_tax="1500"
    )

    invoice = make_invoice(
        items=[item]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEM_TAX_ARITHMETIC"
    )

    assert rule["passed"] is False


# ==========================================
# 10. MISSING HEADER TOTAL
# ==========================================

def test_missing_invoice_total():

    invoice = make_invoice(
        total=None # type: ignore
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "INVOICE_TOTAL_FIELDS_MISSING"
    )

    assert rule["passed"] is False


# ==========================================
# 11. NO LINE ITEMS
# ==========================================

def test_missing_line_items():

    invoice = make_invoice(
        items=[]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEMS_NOT_AVAILABLE"
    )

    assert rule["passed"] is False


# ==========================================
# 12. MISSING UNIT PRICE
# ==========================================

def test_missing_unit_price():

    item = make_line_item(
        unit_price=None # type: ignore
    )

    invoice = make_invoice(
        items=[item]
    )

    results = validate_invoice_arithmetic(invoice)

    rule = get_rule(
        results,
        "LINE_ITEM_FIELDS_MISSING"
    )

    assert rule["passed"] is False
