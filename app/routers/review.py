
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
)
from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
from fastapi.responses import HTMLResponse
from app.schemas import (
    InvoiceRead,
    InvoiceReviewUpdate,
)
from fastapi.templating import Jinja2Templates

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db

from app.models import (
    Invoice,
    AuditLog,
    ValidationResult,
    ClientMembership,
    StaffUser,
)

from app.schemas import InvoiceRead

from app.services.file_storage import BASE_DIR

from app.services.validation_service import (
    validate_and_store_invoice,
)


router = APIRouter(
    prefix="/review",
    tags=["Invoice Review"]
)


templates = Jinja2Templates(
    directory=str(BASE_DIR / "app" / "templates")
)


# ==========================================
# 1. REVIEW QUEUE
# GET /review/queue
# ==========================================

@router.get(
    "/queue",
    response_class=HTMLResponse
)
def review_queue(
    request: Request,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    # Get only client IDs assigned to the logged-in user.
    authorized_clients = (
        select(ClientMembership.client_id)
        .where(
            ClientMembership.user_id == user.id
        )
    )

    statement = (
        select(Invoice)
        .where(
            Invoice.review_status == "needs_review",
            Invoice.client_id.in_(authorized_clients)
        )
        .options(
            selectinload(Invoice.document),
            selectinload(Invoice.client),
            selectinload(Invoice.validation_results),
        )
        .order_by(Invoice.created_at.desc())
    )

    invoices = db.scalars(statement).all()

    return templates.TemplateResponse(
        request=request,
        name="review_queue.html",
        context={
            "invoices": invoices
        }
    )


# ==========================================
# HELPER: FORMAT AUDIT VALUES
# ==========================================

def audit_value(value):

    if value is None:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return str(value)


# ==========================================
# 3. EDIT INVOICE FIELDS
# PATCH /review/invoices/{invoice_id}
# ==========================================

@router.patch(
    "/invoices/{invoice_id}",
    response_model=InvoiceRead
)
def update_invoice_review(
    invoice_id: int,
    payload: InvoiceReviewUpdate,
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
        client_id=invoice.client_id,
        allowed_roles={"admin", "reviewer"}
        )

    updates = payload.model_dump(
        exclude_unset=True
    )

    if not updates:

        raise HTTPException(
            status_code=400,
            detail="No fields were supplied for editing."
        )

    try:

        for field_name, new_value in updates.items():

            # Trim user-entered strings.
            if isinstance(new_value, str):

                new_value = new_value.strip() or None

            old_value = getattr(
                invoice,
                field_name
            )

            if old_value == new_value:
                continue

            # Record every changed field.
            audit = AuditLog(

                client_id=invoice.client_id,

                actor_user_id=user.id,

                invoice_id=invoice.id,

                entity_type="invoice",

                entity_id=invoice.id,

                action="field_updated",

                field_name=field_name,

                old_value=audit_value(old_value),

                new_value=audit_value(new_value)
            )

            db.add(audit)

            setattr(
                invoice,
                field_name,
                new_value
            )

        # Re-run all validation rules after editing.
        validate_and_store_invoice(
            db,
            invoice
        )

        db.commit()

        db.refresh(invoice)

        return invoice

    except Exception:

        db.rollback()

        raise


# ==========================================
# 4. APPROVE INVOICE
# POST /review/invoices/{invoice_id}/approve
# ==========================================

@router.post(
    "/invoices/{invoice_id}/approve",
    response_model=InvoiceRead
)
def approve_invoice(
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
        client_id=invoice.client_id,
        allowed_roles={"admin", "reviewer"}
        )

    # Always calculate fresh validation results.
    validate_and_store_invoice(
        db,
        invoice
    )

    # Find all failed rules, including warnings.
    failed_statement = (
        select(ValidationResult)
        .where(
            ValidationResult.invoice_id == invoice.id,
            ValidationResult.passed.is_(False)
        )
    )

    failed_results = db.scalars(
        failed_statement
    ).all()

    # Do not approve invoices with unresolved failures.
    if failed_results:

        db.commit()

        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    "Invoice cannot be approved because "
                    "validation issues remain."
                ),
                "failed_rules": [
                    {
                        "rule_code": result.rule_code,
                        "severity": result.severity,
                        "message": result.message
                    }
                    for result in failed_results
                ]
            }
        )

    old_status = invoice.review_status

    invoice.review_status = "approved"

    invoice.document.status = "approved"

    # Record approval in audit history.
    approval_audit = AuditLog(

        client_id=invoice.client_id,

        actor_user_id=user.id,

        invoice_id=invoice.id,

        entity_type="invoice",

        entity_id=invoice.id,

        action="approved",

        field_name="review_status",

        old_value=old_status,

        new_value="approved"
    )

    db.add(approval_audit)

    try:

        db.commit()

        db.refresh(invoice)

        return invoice

    except Exception:

        db.rollback()

        raise


@router.get(
    "/invoices/{invoice_id}",
    response_class=HTMLResponse
)
def review_invoice_page(
    request: Request,
    invoice_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    statement = (
        select(Invoice)
        .where(Invoice.id == invoice_id)
        .options(
            selectinload(Invoice.document),
            selectinload(Invoice.client),
            selectinload(Invoice.line_items),
            selectinload(Invoice.validation_results),
        )
    )

    invoice = db.scalar(statement)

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

    return templates.TemplateResponse(
        request=request,
        name="review_detail.html",
        context={
            "invoice": invoice,
            "document": invoice.document
        }
    )

