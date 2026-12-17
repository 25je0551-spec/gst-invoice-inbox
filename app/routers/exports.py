from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
import csv
import io
import os
from app.services.monthly_register import (
    build_monthly_purchase_register
)
from pathlib import Path
from dotenv import load_dotenv
from fastapi.responses import Response
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Client,
    FinancialYear,
    Invoice,
    StaffUser,
)

from app.services.file_storage import BASE_DIR

from app.services.tally_exporter import (
    build_tally_purchase_xml
)
load_dotenv(BASE_DIR / ".env")
router = APIRouter(
    prefix="/exports",
    tags=["Invoice Exports"]
)


# ==========================================
# CSV SAFETY HELPER
# ==========================================

def safe_csv_text(value):

    if value is None:
        return ""

    text = str(value)

    # Prevent spreadsheet formula injection
    stripped = text.lstrip(" \t\r\n")

    if stripped.startswith(("=", "+", "-", "@")):
        return "'" + text

    return text


def amount_text(value):

    if value is None:
        return ""

    return format(value, "f")


# ==========================================
# PURCHASE REGISTER CSV EXPORT
# ==========================================

@router.get(
    "/clients/{client_id}/financial-years/{financial_year_id}/purchase-register.csv",
)
def export_purchase_register(
    client_id: int,
    financial_year_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # --------------------------------------
    # 1. VERIFY CLIENT
    # --------------------------------------

    client = db.get(Client, client_id)

    if client is None:

        raise HTTPException(
            status_code=404,
            detail="Client not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
        )

    # --------------------------------------
    # 2. VERIFY FINANCIAL YEAR
    # --------------------------------------

    financial_year = db.scalar(
        select(FinancialYear).where(
            FinancialYear.id == financial_year_id,
            FinancialYear.client_id == client_id
        )
    )

    if financial_year is None:

        raise HTTPException(
            status_code=404,
            detail="Financial year not found for this client."
        )

    # --------------------------------------
    # 3. FETCH APPROVED INVOICES ONLY
    # --------------------------------------

    statement = (
        select(Invoice)
        .where(
            Invoice.client_id == client_id,
            Invoice.financial_year_id == financial_year_id,
            Invoice.review_status == "approved"
        )
        .order_by(
            Invoice.invoice_date,
            Invoice.id
        )
    )

    invoices = db.scalars(statement).all()

    # --------------------------------------
    # 4. CREATE CSV
    # --------------------------------------

    output = io.StringIO(newline="")

    writer = csv.writer(output)

    # UTF-8 BOM improves compatibility with Excel.
    output.write("\ufeff")

    writer.writerow([
        "Client Name",
        "Financial Year",
        "Invoice Number",
        "Invoice Date",
        "Supplier Name",
        "Supplier GSTIN",
        "Place Of Supply",
        "Taxable Value",
        "CGST",
        "SGST",
        "IGST",
        "Cess",
        "Total Amount"
    ])

    for invoice in invoices:

        writer.writerow([

            safe_csv_text(client.name),

            safe_csv_text(financial_year.label),

            safe_csv_text(invoice.invoice_number),

            (
                invoice.invoice_date.isoformat()
                if invoice.invoice_date
                else ""
            ),

            safe_csv_text(invoice.supplier_name),

            safe_csv_text(invoice.supplier_gstin),

            safe_csv_text(
                invoice.place_of_supply_state_code
            ),

            amount_text(invoice.taxable_value),

            amount_text(invoice.cgst_amount),

            amount_text(invoice.sgst_amount),

            amount_text(invoice.igst_amount),

            amount_text(invoice.cess_amount),

            amount_text(invoice.total_amount)
        ])

    csv_content = output.getvalue()

    output.close()

    # --------------------------------------
    # 5. RETURN DOWNLOADABLE FILE
    # --------------------------------------

    filename = (
        f"purchase_register_"
        f"{client_id}_"
        f"{financial_year.label}.csv"
    )

    return StreamingResponse(

        iter([csv_content]),

        media_type="text/csv; charset=utf-8",

        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        }
    )


# ==========================================
# TALLY PURCHASE VOUCHER XML EXPORT
# ==========================================

@router.get(
    "/clients/{client_id}/financial-years/{financial_year_id}/purchase-vouchers.xml"
)
def export_tally_vouchers(
    client_id: int,
    financial_year_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # --------------------------------------
    # 1. VERIFY CLIENT
    # --------------------------------------

    client = db.get(Client, client_id)

    if client is None:

        raise HTTPException(
            status_code=404,
            detail="Client not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
        )

    # --------------------------------------
    # 2. VERIFY FINANCIAL YEAR
    # --------------------------------------

    financial_year = db.scalar(
        select(FinancialYear).where(
            FinancialYear.id == financial_year_id,
            FinancialYear.client_id == client_id
        )
    )

    if financial_year is None:

        raise HTTPException(
            status_code=404,
            detail="Financial year not found for this client."
        )

    # --------------------------------------
    # 3. FETCH APPROVED INVOICES ONLY
    # --------------------------------------

    statement = (
        select(Invoice)
        .where(
            Invoice.client_id == client_id,
            Invoice.financial_year_id == financial_year_id,
            Invoice.review_status == "approved"
        )
        .order_by(
            Invoice.invoice_date,
            Invoice.id
        )
    )

    invoices = db.scalars(statement).all()

    if not invoices:

        raise HTTPException(
            status_code=404,
            detail="No approved invoices are available for XML export."
        )

    # --------------------------------------
    # 4. READ TALLY CONFIGURATION
    # --------------------------------------

    company_name = os.getenv(
        "TALLY_COMPANY_NAME"
    )

    purchase_ledger = os.getenv(
        "TALLY_PURCHASE_LEDGER",
        "Purchases"
    )

    cgst_ledger = os.getenv(
        "TALLY_INPUT_CGST_LEDGER",
        "Input CGST"
    )

    sgst_ledger = os.getenv(
        "TALLY_INPUT_SGST_LEDGER",
        "Input SGST"
    )

    igst_ledger = os.getenv(
        "TALLY_INPUT_IGST_LEDGER",
        "Input IGST"
    )

    cess_ledger = os.getenv(
        "TALLY_INPUT_CESS_LEDGER",
        "Input Cess"
    )

    # --------------------------------------
    # 5. BUILD XML
    # --------------------------------------

    try:

        xml_content = build_tally_purchase_xml(

            invoices=invoices, # type: ignore

            company_name=company_name,

            purchase_ledger=purchase_ledger,

            cgst_ledger=cgst_ledger,

            sgst_ledger=sgst_ledger,

            igst_ledger=igst_ledger,

            cess_ledger=cess_ledger
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    # --------------------------------------
    # 6. RETURN XML DOWNLOAD
    # --------------------------------------

    filename = (
        f"tally_purchase_vouchers_"
        f"{client_id}_"
        f"{financial_year.label}.xml"
    )

    return Response(

        content=xml_content,

        media_type="application/xml",

        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        }
    )


# ==========================================
# MONTHLY PURCHASE REGISTER CSV
# ==========================================

@router.get(
    "/clients/{client_id}/financial-years/"
    "{financial_year_id}/monthly-purchase-register.csv"
)
def export_monthly_purchase_register(
    client_id: int,
    financial_year_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # --------------------------------------
    # 1. VERIFY CLIENT
    # --------------------------------------

    client = db.get(Client, client_id)

    if client is None:

        raise HTTPException(
            status_code=404,
            detail="Client not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
        )

    # --------------------------------------
    # 2. VERIFY FINANCIAL YEAR
    # --------------------------------------

    financial_year = db.scalar(
        select(FinancialYear).where(
            FinancialYear.id == financial_year_id,
            FinancialYear.client_id == client_id
        )
    )

    if financial_year is None:

        raise HTTPException(
            status_code=404,
            detail="Financial year not found for this client."
        )

    # --------------------------------------
    # 3. FETCH APPROVED INVOICES ONLY
    # --------------------------------------

    statement = (
        select(Invoice)
        .where(
            Invoice.client_id == client_id,
            Invoice.financial_year_id == financial_year_id,
            Invoice.review_status == "approved"
        )
        .order_by(
            Invoice.invoice_date,
            Invoice.id
        )
    )

    invoices = db.scalars(statement).all()

    # --------------------------------------
    # 4. CALCULATE MONTHLY TOTALS
    # --------------------------------------

    try:

        register = build_monthly_purchase_register(
            invoices=invoices, # type: ignore
            start_date=financial_year.start_date,
            end_date=financial_year.end_date
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    # --------------------------------------
    # 5. BUILD CSV FILE
    # --------------------------------------

    output = io.StringIO(newline="")

    output.write("\ufeff")

    writer = csv.writer(output)

    writer.writerow([
        "MONTHLY PURCHASE REGISTER"
    ])

    writer.writerow([
        "Client",
        safe_csv_text(client.name)
    ])

    writer.writerow([
        "Financial Year",
        safe_csv_text(financial_year.label)
    ])

    writer.writerow([
        "Reporting Period",
        financial_year.start_date.isoformat(),
        financial_year.end_date.isoformat()
    ])

    # --------------------------------------
    # MONTHLY SUMMARY
    # --------------------------------------

    writer.writerow([])

    writer.writerow([
        "MONTHLY SUMMARY"
    ])

    writer.writerow([
        "Month",
        "Invoice Count",
        "Taxable Value",
        "CGST",
        "SGST",
        "IGST",
        "Cess",
        "Total Amount"
    ])

    for row in register["monthly_summary"]:

        writer.writerow([

            row["period"],

            row["invoice_count"],

            amount_text(row["taxable_value"]),

            amount_text(row["cgst_amount"]),

            amount_text(row["sgst_amount"]),

            amount_text(row["igst_amount"]),

            amount_text(row["cess_amount"]),

            amount_text(row["total_amount"])

        ])

    # --------------------------------------
    # GRAND TOTAL
    # --------------------------------------

    totals = register["grand_totals"]

    writer.writerow([

        "GRAND TOTAL",

        totals["invoice_count"],

        amount_text(totals["taxable_value"]),

        amount_text(totals["cgst_amount"]),

        amount_text(totals["sgst_amount"]),

        amount_text(totals["igst_amount"]),

        amount_text(totals["cess_amount"]),

        amount_text(totals["total_amount"])

    ])

    # --------------------------------------
    # INDIVIDUAL INVOICE DETAILS
    # --------------------------------------

    writer.writerow([])

    writer.writerow([
        "INVOICE DETAILS"
    ])

    writer.writerow([
        "Invoice ID",
        "Month",
        "Invoice Number",
        "Invoice Date",
        "Supplier Name",
        "Supplier GSTIN",
        "Place Of Supply",
        "Taxable Value",
        "CGST",
        "SGST",
        "IGST",
        "Cess",
        "Total Amount"
    ])

    for row in register["invoice_details"]:

        writer.writerow([

            row["invoice_id"],

            row["month"],

            safe_csv_text(row["invoice_number"]),

            row["invoice_date"].isoformat(),

            safe_csv_text(row["supplier_name"]),

            safe_csv_text(row["supplier_gstin"]),

            safe_csv_text(
                row["place_of_supply_state_code"]
            ),

            amount_text(row["taxable_value"]),

            amount_text(row["cgst_amount"]),

            amount_text(row["sgst_amount"]),

            amount_text(row["igst_amount"]),

            amount_text(row["cess_amount"]),

            amount_text(row["total_amount"])

        ])

    csv_content = output.getvalue()

    output.close()

    # --------------------------------------
    # 6. RETURN DOWNLOAD
    # --------------------------------------

    filename = (
        f"monthly_purchase_register_"
        f"{client_id}_"
        f"{financial_year.label}.csv"
    )

    return StreamingResponse(

        iter([csv_content]),

        media_type="text/csv; charset=utf-8",

        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            )
        }
    )
