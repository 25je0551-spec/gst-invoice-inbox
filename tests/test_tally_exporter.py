
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from app.services.tally_exporter import (
    build_tally_purchase_xml,
    validate_export_invoice,
)


def make_invoice(
    invoice_id=1,
    status="approved",
    total="11800.00",
    supplier="Sample Components Pvt Ltd"
):

    return SimpleNamespace(

        id=invoice_id,

        review_status=status,

        supplier_name=supplier,

        supplier_gstin="09ABCDE1234F1ZY",

        invoice_number=f"TEST-{invoice_id:03d}",

        invoice_date=date(2026, 12, 15),

        taxable_value=Decimal("10000.00"),

        cgst_amount=Decimal("900.00"),

        sgst_amount=Decimal("900.00"),

        igst_amount=Decimal("0.00"),

        cess_amount=Decimal("0.00"),

        total_amount=Decimal(total),
    )


def make_xml(invoice):

    return build_tally_purchase_xml(
        invoices=[invoice],
        company_name="ABC Traders Pvt Ltd"
    )


# ==========================================
# 1. XML IS WELL-FORMED
# ==========================================

def test_xml_is_well_formed():

    xml = make_xml(make_invoice())

    root = ET.fromstring(xml)

    assert root.tag == "ENVELOPE"


# ==========================================
# 2. IMPORT ENVELOPE
# ==========================================

def test_tally_import_envelope():

    root = ET.fromstring(
        make_xml(make_invoice())
    )

    assert root.findtext(
        "./HEADER/TALLYREQUEST"
    ) == "Import Data"

    assert root.findtext(
        "./BODY/IMPORTDATA/REQUESTDESC/REPORTNAME"
    ) == "Vouchers"

    assert root.findtext(
        "./BODY/IMPORTDATA/REQUESTDESC/STATICVARIABLES/SVCURRENTCOMPANY"
    ) == "ABC Traders Pvt Ltd"


# ==========================================
# 3. PURCHASE VOUCHER
# ==========================================

def test_purchase_voucher_fields():

    root = ET.fromstring(
        make_xml(make_invoice())
    )

    voucher = root.find(".//VOUCHER")

    assert voucher is not None

    assert voucher.attrib["VCHTYPE"] == "Purchase"

    assert voucher.attrib["ACTION"] == "Create"

    assert voucher.findtext(
        "VOUCHERTYPENAME"
    ) == "Purchase"

    assert voucher.findtext(
        "DATE"
    ) == "20261215"

    assert voucher.findtext(
        "REFERENCE"
    ) == "TEST-001"


# ==========================================
# 4. ACCOUNTING ENTRIES
# ==========================================

def test_purchase_accounting_entries():

    root = ET.fromstring(
        make_xml(make_invoice())
    )

    entries = root.findall(
        ".//ALLLEDGERENTRIES.LIST"
    )

    values = {
        entry.findtext("LEDGERNAME"): (
            entry.findtext("ISDEEMEDPOSITIVE"),
            entry.findtext("AMOUNT")
        )
        for entry in entries
    }

    assert values["Purchases"] == (
        "Yes", "-10000.00"
    )

    assert values["Input CGST"] == (
        "Yes", "-900.00"
    )

    assert values["Input SGST"] == (
        "Yes", "-900.00"
    )

    assert values["Sample Components Pvt Ltd"] == (
        "No", "11800.00"
    )


# ==========================================
# 5. ZERO TAX LEDGERS ARE OMITTED
# ==========================================

def test_zero_igst_is_not_exported():

    root = ET.fromstring(
        make_xml(make_invoice())
    )

    ledger_names = [
        entry.findtext("LEDGERNAME")
        for entry in root.findall(
            ".//ALLLEDGERENTRIES.LIST"
        )
    ]

    assert "Input IGST" not in ledger_names


# ==========================================
# 6. BILL ALLOCATION
# ==========================================

def test_supplier_bill_allocation():

    root = ET.fromstring(
        make_xml(make_invoice())
    )

    bill = root.find(
        ".//BILLALLOCATIONS.LIST"
    )

    assert bill is not None

    assert bill.findtext("NAME") == "TEST-001"

    assert bill.findtext("BILLTYPE") == "New Ref"

    assert bill.findtext("AMOUNT") == "11800.00"


# ==========================================
# 7. ESCAPE SPECIAL XML CHARACTERS
# ==========================================

def test_xml_special_characters():

    invoice = make_invoice(
        supplier="A & B Components Pvt Ltd"
    )

    root = ET.fromstring(make_xml(invoice))

    assert (
        root.findtext(
            ".//ALLLEDGERENTRIES.LIST/LEDGERNAME"
        ) == "Purchases"
    )

    party_names = [
        entry.findtext("LEDGERNAME")
        for entry in root.findall(
            ".//ALLLEDGERENTRIES.LIST"
        )
    ]

    assert "A & B Components Pvt Ltd" in party_names


# ==========================================
# 8. REJECT UNAPPROVED INVOICE
# ==========================================

def test_unapproved_invoice_is_rejected():

    invoice = make_invoice(
        status="needs_review"
    )

    with pytest.raises(ValueError):

        validate_export_invoice(invoice)


# ==========================================
# 9. REJECT UNBALANCED VOUCHER
# ==========================================

def test_unbalanced_invoice_is_rejected():

    invoice = make_invoice(
        total="11900.00"
    )

    with pytest.raises(ValueError):

        validate_export_invoice(invoice)


# ==========================================
# 10. MULTIPLE VOUCHERS
# ==========================================

def test_multiple_approved_invoices():

    invoices = [
        make_invoice(1),
        make_invoice(2),
        make_invoice(3),
    ]

    xml = build_tally_purchase_xml(
        invoices=invoices
    )

    root = ET.fromstring(xml)

    vouchers = root.findall(".//VOUCHER")

    assert len(vouchers) == 3
