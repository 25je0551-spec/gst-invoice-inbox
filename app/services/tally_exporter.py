
import xml.etree.ElementTree as ET

from datetime import date
from decimal import Decimal
from xml.dom import minidom


ZERO = Decimal("0.00")
CENT = Decimal("0.01")


# ==========================================
# FORMAT HELPERS
# ==========================================

def format_amount(value: Decimal) -> str:

    return format(
        Decimal(value).quantize(CENT),
        ".2f"
    )


def add_element(parent, tag, value):

    element = ET.SubElement(parent, tag)

    element.text = str(value)

    return element


# ==========================================
# VALIDATE INVOICE BEFORE EXPORT
# ==========================================

def validate_export_invoice(invoice):

    required_fields = [
        "supplier_name",
        "supplier_gstin",
        "invoice_number",
        "invoice_date",
        "taxable_value",
        "cgst_amount",
        "sgst_amount",
        "igst_amount",
        "cess_amount",
        "total_amount",
    ]

    for field in required_fields:

        if getattr(invoice, field) is None:

            raise ValueError(
                f"Invoice {invoice.id}: "
                f"Required field '{field}' is missing."
            )

    if invoice.review_status != "approved":

        raise ValueError(
            f"Invoice {invoice.id} is not approved."
        )

    if not isinstance(invoice.invoice_date, date):

        raise ValueError(
            f"Invoice {invoice.id} has an invalid invoice date."
        )

    if not invoice.supplier_name.strip():

        raise ValueError(
            f"Invoice {invoice.id} has no supplier name."
        )

    if not invoice.invoice_number.strip():

        raise ValueError(
            f"Invoice {invoice.id} has no invoice number."
        )

    # Ensure all accounting amounts are non-negative.
    amounts = {
        "taxable_value": invoice.taxable_value,
        "cgst_amount": invoice.cgst_amount,
        "sgst_amount": invoice.sgst_amount,
        "igst_amount": invoice.igst_amount,
        "cess_amount": invoice.cess_amount,
        "total_amount": invoice.total_amount,
    }

    for field, value in amounts.items():

        if Decimal(value) < ZERO:

            raise ValueError(
                f"Invoice {invoice.id}: "
                f"{field} cannot be negative."
            )

    # Confirm that debit and credit values balance.
    expected_total = (
        invoice.taxable_value
        + invoice.cgst_amount
        + invoice.sgst_amount
        + invoice.igst_amount
        + invoice.cess_amount
    ).quantize(CENT)

    actual_total = invoice.total_amount.quantize(CENT)

    if expected_total != actual_total:

        raise ValueError(
            f"Invoice {invoice.id}: "
            f"Voucher is not balanced. "
            f"Expected {expected_total}, "
            f"found {actual_total}."
        )


# ==========================================
# CREATE ONE TALLY LEDGER ENTRY
# ==========================================

def add_ledger_entry(
    voucher,
    ledger_name: str,
    amount: Decimal,
    is_debit: bool,
    is_party: bool = False,
    reference: str | None = None
):

    amount = Decimal(amount).quantize(CENT)

    if amount == ZERO:
        return

    entry = ET.SubElement(
        voucher,
        "ALLLEDGERENTRIES.LIST"
    )

    add_element(
        entry,
        "LEDGERNAME",
        ledger_name
    )

    add_element(
        entry,
        "ISDEEMEDPOSITIVE",
        "Yes" if is_debit else "No"
    )

    if is_party:

        add_element(
            entry,
            "ISPARTYLEDGER",
            "Yes"
        )

    # Tally accounting convention:
    # Debit = negative amount
    # Credit = positive amount

    signed_amount = -amount if is_debit else amount

    add_element(
        entry,
        "AMOUNT",
        format_amount(signed_amount)
    )

    # Track the supplier's outstanding bill.
    if is_party and reference:

        bill = ET.SubElement(
            entry,
            "BILLALLOCATIONS.LIST"
        )

        add_element(
            bill,
            "NAME",
            reference
        )

        add_element(
            bill,
            "BILLTYPE",
            "New Ref"
        )

        add_element(
            bill,
            "AMOUNT",
            format_amount(signed_amount)
        )


# ==========================================
# BUILD PURCHASE VOUCHER
# ==========================================

def build_purchase_voucher(
    request_data,
    invoice,
    purchase_ledger: str,
    cgst_ledger: str,
    sgst_ledger: str,
    igst_ledger: str,
    cess_ledger: str
):

    validate_export_invoice(invoice)

    # Create voucher object.
    voucher = ET.SubElement(
        request_data,
        "TALLYMESSAGE",
        {
            "xmlns:UDF": "TallyUDF"
        }
    )

    voucher_data = ET.SubElement(
        voucher,
        "VOUCHER",
        {
            "VCHTYPE": "Purchase",
            "ACTION": "Create",
            "OBJVIEW": "Accounting Voucher View",
        }
    )

    add_element(
        voucher_data,
        "DATE",
        invoice.invoice_date.strftime("%Y%m%d")
    )

    add_element(
        voucher_data,
        "VOUCHERTYPENAME",
        "Purchase"
    )

    add_element(
        voucher_data,
        "REFERENCE",
        invoice.invoice_number
    )

    add_element(
        voucher_data,
        "REFERENCEDATE",
        invoice.invoice_date.strftime("%Y%m%d")
    )

    add_element(
        voucher_data,
        "PARTYLEDGERNAME",
        invoice.supplier_name
    )

    add_element(
        voucher_data,
        "PERSISTEDVIEW",
        "Accounting Voucher View"
    )

    add_element(
        voucher_data,
        "ISINVOICE",
        "No"
    )

    add_element(
        voucher_data,
        "NARRATION",
        (
            f"Imported from GST Invoice Inbox. "
            f"Supplier GSTIN: {invoice.supplier_gstin}. "
            f"Source Invoice ID: {invoice.id}."
        )
    )

    # ======================================
    # DEBIT: PURCHASE LEDGER
    # ======================================

    add_ledger_entry(
        voucher_data,
        purchase_ledger,
        invoice.taxable_value,
        is_debit=True
    )

    # ======================================
    # DEBIT: INPUT CGST
    # ======================================

    add_ledger_entry(
        voucher_data,
        cgst_ledger,
        invoice.cgst_amount,
        is_debit=True
    )

    # ======================================
    # DEBIT: INPUT SGST
    # ======================================

    add_ledger_entry(
        voucher_data,
        sgst_ledger,
        invoice.sgst_amount,
        is_debit=True
    )

    # ======================================
    # DEBIT: INPUT IGST
    # ======================================

    add_ledger_entry(
        voucher_data,
        igst_ledger,
        invoice.igst_amount,
        is_debit=True
    )

    # ======================================
    # DEBIT: INPUT CESS
    # ======================================

    add_ledger_entry(
        voucher_data,
        cess_ledger,
        invoice.cess_amount,
        is_debit=True
    )

    # ======================================
    # CREDIT: SUPPLIER LEDGER
    # ======================================

    add_ledger_entry(
        voucher_data,
        invoice.supplier_name,
        invoice.total_amount,
        is_debit=False,
        is_party=True,
        reference=invoice.invoice_number
    )

    return voucher_data


# ==========================================
# GENERATE COMPLETE TALLY XML DOCUMENT
# ==========================================

def build_tally_purchase_xml(
    invoices: list,
    company_name: str | None = None,
    purchase_ledger: str = "Purchases",
    cgst_ledger: str = "Input CGST",
    sgst_ledger: str = "Input SGST",
    igst_ledger: str = "Input IGST",
    cess_ledger: str = "Input Cess",
) -> str:

    envelope = ET.Element("ENVELOPE")

    # --------------------------------------
    # HEADER
    # --------------------------------------

    header = ET.SubElement(
        envelope,
        "HEADER"
    )

    add_element(
        header,
        "VERSION",
        "1"
    )

    add_element(
        header,
        "TALLYREQUEST",
        "Import Data"
    )

    # --------------------------------------
    # BODY / IMPORT DATA
    # --------------------------------------

    body = ET.SubElement(
        envelope,
        "BODY"
    )

    import_data = ET.SubElement(
        body,
        "IMPORTDATA"
    )

    request_desc = ET.SubElement(
        import_data,
        "REQUESTDESC"
    )

    add_element(
        request_desc,
        "REPORTNAME",
        "Vouchers"
    )

    static_variables = ET.SubElement(
        request_desc,
        "STATICVARIABLES"
    )

    if company_name and company_name.strip():

        add_element(
            static_variables,
            "SVCURRENTCOMPANY",
            company_name.strip()
        )

    request_data = ET.SubElement(
        import_data,
        "REQUESTDATA"
    )

    # --------------------------------------
    # BUILD EACH APPROVED VOUCHER
    # --------------------------------------

    for invoice in invoices:

        build_purchase_voucher(
            request_data=request_data,
            invoice=invoice,
            purchase_ledger=purchase_ledger,
            cgst_ledger=cgst_ledger,
            sgst_ledger=sgst_ledger,
            igst_ledger=igst_ledger,
            cess_ledger=cess_ledger
        )

    # --------------------------------------
    # PRETTY PRINT XML
    # --------------------------------------

    raw_xml = ET.tostring(
        envelope,
        encoding="utf-8"
    )

    formatted_xml = minidom.parseString(
        raw_xml
    ).toprettyxml(
        indent="  ",
        encoding="utf-8"
    )

    return formatted_xml.decode("utf-8")
