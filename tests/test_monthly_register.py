
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.monthly_register import (
    build_monthly_purchase_register
)


def make_invoice(
    invoice_id,
    invoice_date,
    taxable="10000",
    cgst="900",
    sgst="900",
    igst="0",
    cess="0",
    total="11800",
    status="approved"
):

    return SimpleNamespace(

        id=invoice_id,

        review_status=status,

        invoice_date=invoice_date,

        invoice_number=f"INV-{invoice_id:03d}",

        supplier_name="Sample Supplier Pvt Ltd",

        supplier_gstin="09ABCDE1234F1ZY",

        place_of_supply_state_code="09",

        taxable_value=Decimal(taxable) if taxable is not None else None,

        cgst_amount=Decimal(cgst) if cgst is not None else None,

        sgst_amount=Decimal(sgst) if sgst is not None else None,

        igst_amount=Decimal(igst) if igst is not None else None,

        cess_amount=Decimal(cess) if cess is not None else None,

        total_amount=Decimal(total) if total is not None else None,
    )


FY_START = date(2026, 4, 1)

FY_END = date(2027, 3, 31)


# ==========================================
# 1. ALL 12 MONTHS ARE PRESENT
# ==========================================

def test_register_contains_all_financial_year_months():

    result = build_monthly_purchase_register(
        invoices=[],
        start_date=FY_START,
        end_date=FY_END
    )

    assert len(result["monthly_summary"]) == 12

    assert result["monthly_summary"][0]["period"] == "April 2026"

    assert result["monthly_summary"][-1]["period"] == "March 2027"


# ==========================================
# 2. APRIL TOTALS
# ==========================================

def test_april_monthly_totals():

    invoices = [
        make_invoice(
            1,
            date(2026, 4, 5)
        ),
        make_invoice(
            2,
            date(2026, 4, 20),
            taxable="20000",
            cgst="1800",
            sgst="1800",
            total="23600"
        )
    ]

    result = build_monthly_purchase_register(
        invoices,
        FY_START,
        FY_END
    )

    april = next(
        row for row in result["monthly_summary"]
        if row["period_key"] == "2026-04"
    )

    assert april["invoice_count"] == 2

    assert april["taxable_value"] == Decimal("30000.00")

    assert april["cgst_amount"] == Decimal("2700.00")

    assert april["sgst_amount"] == Decimal("2700.00")

    assert april["total_amount"] == Decimal("35400.00")


# ==========================================
# 3. EMPTY MONTH TOTALS
# ==========================================

def test_empty_month_has_zero_totals():

    result = build_monthly_purchase_register(
        invoices=[],
        start_date=FY_START,
        end_date=FY_END
    )

    may = next(
        row for row in result["monthly_summary"]
        if row["period_key"] == "2026-05"
    )

    assert may["invoice_count"] == 0

    assert may["taxable_value"] == Decimal("0.00")


# ==========================================
# 4. FINANCIAL YEAR GRAND TOTAL
# ==========================================

def test_grand_totals():

    invoices = [
        make_invoice(1, date(2026, 4, 5)),
        make_invoice(2, date(2026, 5, 5)),
    ]

    result = build_monthly_purchase_register(
        invoices,
        FY_START,
        FY_END
    )

    totals = result["grand_totals"]

    assert totals["invoice_count"] == 2

    assert totals["taxable_value"] == Decimal("20000.00")

    assert totals["total_amount"] == Decimal("23600.00")


# ==========================================
# 5. INVOICE DETAILS PRESERVED
# ==========================================

def test_invoice_details_are_preserved():

    invoice = make_invoice(
        10,
        date(2026, 6, 15)
    )

    result = build_monthly_purchase_register(
        [invoice],
        FY_START,
        FY_END
    )

    detail = result["invoice_details"][0]

    assert detail["invoice_id"] == 10

    assert detail["invoice_number"] == "INV-010"

    assert detail["month"] == "June 2026"


# ==========================================
# 6. REJECT NON-APPROVED INVOICE
# ==========================================

def test_reject_non_approved_invoice():

    invoice = make_invoice(
        1,
        date(2026, 4, 5),
        status="needs_review"
    )

    with pytest.raises(ValueError):

        build_monthly_purchase_register(
            [invoice],
            FY_START,
            FY_END
        )


# ==========================================
# 7. REJECT OUTSIDE FINANCIAL YEAR
# ==========================================

def test_reject_outside_financial_year():

    invoice = make_invoice(
        1,
        date(2027, 4, 1)
    )

    with pytest.raises(ValueError):

        build_monthly_purchase_register(
            [invoice],
            FY_START,
            FY_END
        )


# ==========================================
# 8. REJECT MISSING INVOICE DATE
# ==========================================

def test_reject_missing_invoice_date():

    invoice = make_invoice(
        1,
        None
    )

    with pytest.raises(ValueError):

        build_monthly_purchase_register(
            [invoice],
            FY_START,
            FY_END
        )


# ==========================================
# 9. REJECT MISSING MONEY FIELD
# ==========================================

def test_reject_missing_tax_amount():

    invoice = make_invoice(
        1,
        date(2026, 4, 5),
        cgst=None # type: ignore
    )

    with pytest.raises(ValueError):

        build_monthly_purchase_register(
            [invoice],
            FY_START,
            FY_END
        )


# ==========================================
# 10. SORT INVOICE DETAILS BY DATE
# ==========================================

def test_invoice_details_sorted_by_date():

    invoices = [
        make_invoice(2, date(2026, 5, 20)),
        make_invoice(1, date(2026, 4, 5)),
    ]

    result = build_monthly_purchase_register(
        invoices,
        FY_START,
        FY_END
    )

    ids = [
        row["invoice_id"]
        for row in result["invoice_details"]
    ]

    assert ids == [1, 2]
