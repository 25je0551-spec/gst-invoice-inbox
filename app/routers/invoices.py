
from decimal import Decimal
from pathlib import Path
from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
from app.services.llm_extractor import (
    extract_invoice_data_with_groq,
    get_extraction_mode, # type: ignore
)
from app.services.validation_service import (
    validate_and_store_invoice
)
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Document,
    Invoice,
    InvoiceLineItem,
    StaffUser,
)
from app.schemas import InvoiceRead
from app.services.file_storage import BASE_DIR
from app.services.ocr_service import extract_document_text

from app.services.pdf_extractor import (
    extract_invoice_data_from_text
)


router = APIRouter(
    tags=["Invoice Processing"]
)

templates = Jinja2Templates(
    directory=str(BASE_DIR / "app" / "templates")
)


def calculate_tax_rate(
    tax_amount: Decimal | None,
    taxable_value: Decimal | None
) -> Decimal | None:
    """
    Calculate the effective tax rate for a line item.
    """

    if tax_amount is None:
        return None

    if taxable_value is None or taxable_value == 0:
        return None

    return (
        tax_amount * Decimal("100") / taxable_value
    ).quantize(Decimal("0.01"))


# ==========================================
# 1. EXTRACT INVOICE FROM DOCUMENT
# POST /documents/{document_id}/extract
# ==========================================

@router.post(
    "/documents/{document_id}/extract",
    response_model=InvoiceRead
)
def extract_document(
    document_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    

    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=document.client_id
        )

    # Avoid creating multiple invoices
    # from the same uploaded document.
    if document.invoice is not None:
        return document.invoice

    # Resolve the stored file path safely.
    project_root = BASE_DIR.resolve()

    pdf_path = (
        project_root / document.stored_path
    ).resolve()

    try:
        pdf_path.relative_to(project_root)

    except ValueError:
        raise HTTPException(
            status_code=500,
            detail="Invalid document storage path."
        )

    if not pdf_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original PDF file is missing."
        )

    # Extract PDF information.
    
    # Step 1: Extract raw text from the uploaded document
    try:

        raw_text, extraction_method = extract_document_text(
            pdf_path
        )

    except ValueError as exc:

        document.status = "extraction_failed"
        db.commit()

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except RuntimeError as exc:

        document.status = "extraction_failed"
        db.commit()

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc


    # Step 2: Convert raw text into structured invoice data

        
    # Determine extraction mode
    extraction_mode = get_extraction_mode()

    try:

        if extraction_mode == "llm":

            # Use Groq for flexible invoice layouts
            extracted = extract_invoice_data_with_groq(
                raw_text
            )

            structured_method = "groq_json_schema"

        elif extraction_mode == "regex":

            # Use deterministic extraction for labelled invoices
            extracted = extract_invoice_data_from_text(
                raw_text
            )

            structured_method = "regex"

        else:

            raise RuntimeError(
                "Invalid EXTRACTION_MODE. "
                "Choose either 'llm' or 'regex'."
            )

    except ValueError as exc:

        document.status = "extraction_failed"
        db.commit()

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    except RuntimeError as exc:

        document.status = "extraction_failed"
        db.commit()

        raise HTTPException(
            status_code=503,
            detail=str(exc)
        ) from exc


    
    # Create the invoice database record.
    invoice = Invoice(

        document_id=document.id,
        client_id=document.client_id,
        financial_year_id=document.financial_year_id,

        supplier_name=extracted.supplier_name,
        supplier_gstin=extracted.supplier_gstin,
        recipient_gstin=extracted.recipient_gstin,

        invoice_number=extracted.invoice_number,
        invoice_date=extracted.invoice_date,

        place_of_supply_state_code=(
            extracted.place_of_supply_state_code
        ),

        taxable_value=extracted.taxable_value,

        cgst_amount=extracted.cgst_amount,
        sgst_amount=extracted.sgst_amount,
        igst_amount=extracted.igst_amount,
        cess_amount=extracted.cess_amount,

        total_amount=extracted.total_amount,

        review_status="pending",
        extraction_method=structured_method,

        # Save extracted values for traceability.
        raw_extracted_data={
            "raw_text": raw_text,
            "text_extraction_method": extraction_method,
            "structured_extraction_method": structured_method,
            "fields": extracted.model_dump(mode="json")
            }
    )

    
    
    # ======================================
    # CREATE LINE ITEMS
    # ======================================

    if extracted.line_items:

        is_single_line_item = (
            len(extracted.line_items) == 1
        )

        for item in extracted.line_items:

            # Start with values explicitly extracted by the LLM.
            taxable_value = item.taxable_value

            cgst_rate = item.cgst_rate
            sgst_rate = item.sgst_rate
            igst_rate = item.igst_rate

            total_tax = item.total_tax

            # ----------------------------------
            # SINGLE LINE ITEM FALLBACK
            # ----------------------------------

            # If there is only one line item,
            # invoice-level taxable value and taxes
            # can be attributed to that item.
            #
            # This must NOT be used for multiple
            # line items because tax allocation
            # would be ambiguous.

            if is_single_line_item:

                if taxable_value is None:
                    taxable_value = extracted.taxable_value

                # Derive effective tax rates from
                # invoice-header tax amounts.
                if cgst_rate is None:

                    cgst_rate = calculate_tax_rate(
                        extracted.cgst_amount,
                        taxable_value
                    )

                if sgst_rate is None:

                    sgst_rate = calculate_tax_rate(
                        extracted.sgst_amount,
                        taxable_value
                    )

                if igst_rate is None:

                    igst_rate = calculate_tax_rate(
                        extracted.igst_amount,
                        taxable_value
                    )

                # Derive the line-item GST tax amount
                # from invoice-header GST components.
                #
                # Cess remains separately represented
                # at the invoice-header level.

                header_gst_amounts = [
                    extracted.cgst_amount,
                    extracted.sgst_amount,
                    extracted.igst_amount
                ]

                if (
                    total_tax is None
                    and all(
                        amount is not None
                        for amount in header_gst_amounts
                    )
                ):

                    total_tax = sum(
                        header_gst_amounts, # type: ignore
                        Decimal("0.00")
                    ) # type: ignore

            # ----------------------------------
            # SAVE LINE ITEM
            # ----------------------------------

            line_item = InvoiceLineItem(

                description=(
                    item.description or "Unspecified item"
                ),

                hsn_sac=item.hsn_sac,

                quantity=item.quantity,

                unit_price=item.unit_price,

                taxable_value=taxable_value,

                cgst_rate=cgst_rate,

                sgst_rate=sgst_rate,

                igst_rate=igst_rate,

                total_tax=total_tax
            )

            invoice.line_items.append(line_item)



    # Maintain compatibility with deterministic extraction.
    elif extracted.description:

        tax_values = [
            value
            for value in [
                extracted.cgst_amount,
                extracted.sgst_amount,
                extracted.igst_amount,
                extracted.cess_amount
            ]
            if value is not None
        ]

        total_tax = (
            sum(tax_values, Decimal("0.00"))
            if tax_values
            else None
        )

        line_item = InvoiceLineItem(

            description=extracted.description,

            hsn_sac=extracted.hsn_sac,

            quantity=extracted.quantity,

            unit_price=extracted.unit_price,

            taxable_value=extracted.taxable_value,

            cgst_rate=calculate_tax_rate(
                extracted.cgst_amount,
                extracted.taxable_value
            ),

            sgst_rate=calculate_tax_rate(
                extracted.sgst_amount,
                extracted.taxable_value
            ),

            igst_rate=calculate_tax_rate(
                extracted.igst_amount,
                extracted.taxable_value
            ),

            total_tax=total_tax
        )

        invoice.line_items.append(line_item)


    db.add(invoice)

    try:

        # Generate invoice ID before validation
        db.flush()

        # Automatically validate extracted GSTINs
        validate_and_store_invoice(
            db,
            invoice
        )

        # Save invoice and validation results together
        db.commit()

        db.refresh(invoice)
        return invoice

    except Exception:
        db.rollback()
        raise




# ==========================================
# 2. GET INVOICE DETAILS AS JSON
# GET /invoices/{invoice_id}
# ==========================================

@router.get(
    "/invoices/{invoice_id}",
    response_model=InvoiceRead
)
def get_invoice(
    invoice_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    invoice = db.get(Invoice, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=invoice.client_id
        )

    return invoice


# ==========================================
# 3. SERVE ORIGINAL PDF
# GET /documents/{document_id}/file
# ==========================================

@router.get(
    "/documents/{document_id}/file",
    name="document_file"
)
def get_document_file(
    document_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=document.client_id
        )

    project_root = BASE_DIR.resolve()

    pdf_path = (
        project_root / document.stored_path
    ).resolve()

    try:
        pdf_path.relative_to(project_root)

    except ValueError:
        raise HTTPException(
            status_code=500,
            detail="Invalid document storage path."
        )

    if not pdf_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Original document file not found."
        )

    return FileResponse(
        path=str(pdf_path),
        media_type=document.mime_type,
        filename=document.original_filename,
        content_disposition_type="inline"
        )


# ==========================================
# 4. INVOICE DETAIL PAGE
# GET /invoices/{invoice_id}/page
# ==========================================

@router.get(
    "/invoices/{invoice_id}/page",
    response_class=HTMLResponse
)
def invoice_detail_page(
    request: Request,
    invoice_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    invoice = db.get(Invoice, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=invoice.client_id
        )

    document = invoice.document

    return templates.TemplateResponse(
        request=request,
        name="invoice_detail.html",
        context={
            "invoice": invoice,
            "document": document
        }
    )


# ==========================================
# RE-RUN GSTIN VALIDATION
# POST /invoices/{invoice_id}/validate
# ==========================================

@router.post(
    "/invoices/{invoice_id}/validate",
    response_model=InvoiceRead
)
def validate_existing_invoice(
    invoice_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    invoice = db.get(Invoice, invoice_id)

    if invoice is None:

        raise HTTPException(
            status_code=404,
            detail="Invoice not found."
        )
    ensure_client_access(
        db=db,
        user=user,
        client_id=invoice.client_id
        )

    validate_and_store_invoice(
        db,
        invoice
    )

    db.commit()

    db.refresh(invoice)

    return invoice



