
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.supply_validator import (
    validate_invoice_supply
)


def make_invoice(
    supplier_gstin="09ABCDE1234F1ZY",
    place="09",
    cgst="900.00",
    sgst="900.00",
    igst="0.00"
):

    return SimpleNamespace(

        supplier_gstin=supplier_gstin,

        place_of_supply_state_code=place,

        cgst_amount=(
            Decimal(cgst) if cgst is not None else None
        ),

        sgst_amount=(
            Decimal(sgst) if sgst is not None else None
        ),

        igst_amount=(
            Decimal(igst) if igst is not None else None
        )
    )


def get_rule(results, code):

    return next(
        result for result in results
        if result["rule_code"] == code
    )


# ==========================================
# 1. VALID INTRA-STATE INVOICE
# ==========================================

def test_valid_intrastate_invoice():

    invoice = make_invoice()

    results = validate_invoice_supply(invoice)

    assert get_rule(
        results, "SUPPLY_NATURE"
    )["passed"] is True

    assert get_rule(
        results, "INTRASTATE_CGST_SGST"
    )["passed"] is True


# ==========================================
# 2. INVALID INTRA-STATE IGST
# ==========================================

def test_intrastate_igst_used():

    invoice = make_invoice(
        cgst="0",
        sgst="0",
        igst="1800"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "INTRASTATE_IGST_USED"
    )

    assert rule["passed"] is False


# ==========================================
# 3. UNEQUAL CGST AND SGST
# ==========================================

def test_intrastate_tax_mismatch():

    invoice = make_invoice(
        cgst="1200",
        sgst="600",
        igst="0"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results,
        "INTRASTATE_CGST_SGST_MISMATCH"
    )

    assert rule["passed"] is False


# ==========================================
# 4. VALID INTER-STATE INVOICE
# ==========================================

def test_valid_interstate_invoice():

    invoice = make_invoice(
        supplier_gstin="09ABCDE1234F1ZY",
        place="27",
        cgst="0",
        sgst="0",
        igst="1800"
    )

    results = validate_invoice_supply(invoice)

    assert get_rule(
        results, "SUPPLY_NATURE"
    )["details"]["supply_type"] == "INTER_STATE"

    assert get_rule(
        results, "INTERSTATE_TAX_SPLIT"
    )["passed"] is True


# ==========================================
# 5. INVALID INTER-STATE CGST/SGST
# ==========================================

def test_interstate_cgst_sgst_used():

    invoice = make_invoice(
        supplier_gstin="09ABCDE1234F1ZY",
        place="27",
        cgst="900",
        sgst="900",
        igst="0"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "INTERSTATE_CGST_SGST_USED"
    )

    assert rule["passed"] is False


# ==========================================
# 6. MISSING PLACE OF SUPPLY
# ==========================================

def test_missing_place_of_supply():

    invoice = make_invoice(
        place=None # type: ignore
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "PLACE_OF_SUPPLY_MISSING"
    )

    assert rule["passed"] is False
    assert rule["severity"] == "warning"


# ==========================================
# 7. INVALID PLACE OF SUPPLY CODE
# ==========================================

def test_invalid_place_of_supply():

    invoice = make_invoice(
        place="99"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "PLACE_OF_SUPPLY_INVALID"
    )

    assert rule["passed"] is False


# ==========================================
# 8. INVALID SUPPLIER GSTIN STATE
# ==========================================

def test_unavailable_supplier_state():

    invoice = make_invoice(
        supplier_gstin="O9ABCDE1234F1ZY",
        place="09"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "SUPPLIER_STATE_UNAVAILABLE"
    )

    assert rule["passed"] is False
    assert rule["severity"] == "warning"


# ==========================================
# 9. MISSING TAX COMPONENTS
# ==========================================

def test_missing_tax_components():

    invoice = make_invoice(
        cgst=None, # type: ignore
        sgst=None, # type: ignore
        igst=None # type: ignore
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "TAX_COMPONENTS_MISSING"
    )

    assert rule["passed"] is False


# ==========================================
# 10. MISSING CGST OR SGST
# ==========================================

def test_missing_intrastate_component():

    invoice = make_invoice(
        cgst="900",
        sgst=None, # type: ignore
        igst="0"
    )

    results = validate_invoice_supply(invoice)

    rule = get_rule(
        results, "INTRASTATE_TAX_COMPONENT_MISSING"
    )

    assert rule["passed"] is False
