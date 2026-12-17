
import re

from datetime import datetime
from decimal import Decimal, InvalidOperation

from app.schemas import ExtractedInvoiceData


# ==========================================
# 1. EXTRACT TEXT AFTER A FIELD LABEL
# ==========================================

def extract_text_field(
    text: str,
    label: str
) -> str | None:

    pattern = (
        rf"^\s*{re.escape(label)}\s*:\s*(.*?)\s*$"
    )

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE | re.MULTILINE
    )

    if not match:
        return None

    value = match.group(1).strip()

    return value or None


# ==========================================
# 2. EXTRACT DECIMAL VALUES
# ==========================================

def extract_decimal_field(
    text: str,
    label: str
) -> Decimal | None:

    raw_value = extract_text_field(
        text,
        label
    )

    if raw_value is None:
        return None

    cleaned_value = (
        raw_value
        .replace(",", "")
        .replace("₹", "")
        .replace("INR", "")
        .strip()
    )

    try:

        return Decimal(cleaned_value)

    except InvalidOperation as exc:

        raise ValueError(
            f"Invalid numeric value for '{label}': {raw_value}"
        ) from exc


# ==========================================
# 3. EXTRACT INVOICE DATE
# ==========================================

def extract_invoice_date(text: str):

    raw_date = extract_text_field(
        text,
        "Invoice Date"
    )

    if not raw_date:
        return None

    supported_formats = [
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d.%m.%Y",
    ]

    for date_format in supported_formats:

        try:

            return datetime.strptime(
                raw_date,
                date_format
            ).date()

        except ValueError:
            continue

    raise ValueError(
        f"Unsupported invoice date format: {raw_date}"
    )


# ==========================================
# 4. EXTRACT PLACE OF SUPPLY STATE CODE
# ==========================================

def extract_state_code(text: str) -> str | None:

    pattern = (
        r"^\s*Place of Supply\s*:\s*(\d{2})\b"
    )

    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE | re.MULTILINE
    )

    if not match:
        return None

    return match.group(1)


# ==========================================
# 5. STRUCTURED INVOICE EXTRACTION
# ==========================================

def extract_invoice_data_from_text(
    text: str
) -> ExtractedInvoiceData:

    if not text or not text.strip():

        raise ValueError(
            "No text available for invoice extraction."
        )

    data = ExtractedInvoiceData(

        supplier_name=extract_text_field(
            text,
            "Supplier Name"
        ),

        supplier_gstin=extract_text_field(
            text,
            "Supplier GSTIN"
        ),

        recipient_gstin=extract_text_field(
            text,
            "Recipient GSTIN"
        ),

        invoice_number=extract_text_field(
            text,
            "Invoice Number"
        ),

        invoice_date=extract_invoice_date(text),

        place_of_supply_state_code=extract_state_code(
            text
        ),

        taxable_value=extract_decimal_field(
            text,
            "Taxable Value"
        ),

        cgst_amount=extract_decimal_field(
            text,
            "CGST"
        ),

        sgst_amount=extract_decimal_field(
            text,
            "SGST"
        ),

        igst_amount=extract_decimal_field(
            text,
            "IGST"
        ),

        cess_amount=extract_decimal_field(
            text,
            "Cess"
        ),

        total_amount=extract_decimal_field(
            text,
            "TOTAL AMOUNT"
        ),

        description=extract_text_field(
            text,
            "Description"
        ),

        hsn_sac=extract_text_field(
            text,
            "HSN"
        ),

        quantity=extract_decimal_field(
            text,
            "Quantity"
        ),

        unit_price=extract_decimal_field(
            text,
            "Unit Price"
        )
    )

    # Check that at least one important invoice
    # identifier was recognised.

    if not any([
        data.supplier_gstin,
        data.invoice_number,
        data.taxable_value
    ]):

        raise ValueError(
            "No supported invoice fields were identified."
        )

    return data
