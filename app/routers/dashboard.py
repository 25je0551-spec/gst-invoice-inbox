from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from fastapi.responses import HTMLResponse

from fastapi.templating import Jinja2Templates

from sqlalchemy import func, select

from sqlalchemy.orm import (
    Session,
    selectinload,
)

from app.database import get_db

from app.models import (
    Client,
    ClientMembership,
    Document,
    FinancialYear,
    Invoice,
    ValidationResult,
    StaffUser,
)

from app.services.file_storage import BASE_DIR


router = APIRouter(
    prefix="/dashboard",
    tags=["Processing Dashboard"]
)


templates = Jinja2Templates(
    directory=str(BASE_DIR / "app" / "templates")
)


# ==========================================
# 1. VALIDATE DASHBOARD FILTERS
# ==========================================

def get_dashboard_filters(
    client_id,
    financial_year_id,
    user,
    db
):

    # Get the IDs of clients assigned to this user.
    authorized_clients = (
        select(ClientMembership.client_id)
        .where(
            ClientMembership.user_id == user.id
        )
    )

    # Always restrict dashboard data to assigned clients.
    invoice_filters = [
        Invoice.client_id.in_(authorized_clients)
    ]

    document_filters = [
        Document.client_id.in_(authorized_clients)
    ]

    # If a specific client is selected, verify access.
    if client_id is not None:

        ensure_client_access(
            db=db,
            user=user,
            client_id=client_id
        )

        invoice_filters.append(
            Invoice.client_id == client_id
        )

        document_filters.append(
            Document.client_id == client_id
        )

    if financial_year_id is not None:

        if client_id is None:

            raise HTTPException(
                status_code=400,
                detail=(
                    "Client ID is required when "
                    "filtering by financial year."
                )
            )

        financial_year = db.scalar(
            select(FinancialYear).where(
                FinancialYear.id == financial_year_id,
                FinancialYear.client_id == client_id
            )
        )

        if financial_year is None:

            raise HTTPException(
                status_code=404,
                detail=(
                    "Financial year not found for this client."
                )
            )

        invoice_filters.append(
            Invoice.financial_year_id == financial_year_id
        )

        document_filters.append(
            Document.financial_year_id == financial_year_id
        )

    return invoice_filters, document_filters
# ==========================================
# 2. BUILD DASHBOARD STATISTICS
# ==========================================

def build_dashboard_data(
    db: Session,
    user: StaffUser,
    client_id=None,
    financial_year_id=None
):

    invoice_filters, document_filters = (
        get_dashboard_filters(
            client_id,
            financial_year_id,
            user,
            db
        )
    ) # type: ignore

    # --------------------------------------
    # DOCUMENT COUNTS
    # --------------------------------------

    document_total_query = (
        select(func.count(Document.id))
    )

    document_status_query = (
        select(
            Document.status,
            func.count(Document.id)
        )
        .group_by(Document.status)
    )

    if document_filters:

        document_total_query = (
            document_total_query.where(*document_filters)
        )

        document_status_query = (
            document_status_query.where(*document_filters)
        )

    total_documents = db.scalar(
        document_total_query
    ) or 0

    document_status_counts = {
        "uploaded": 0,
        "extracted": 0,
        "extraction_failed": 0,
        "approved": 0,
        "rejected": 0,
    }

    for status, count in db.execute(
        document_status_query
    ).all():

        document_status_counts[status] = count

    # --------------------------------------
    # INVOICE COUNTS
    # --------------------------------------

    invoice_total_query = (
        select(func.count(Invoice.id))
    )

    invoice_status_query = (
        select(
            Invoice.review_status,
            func.count(Invoice.id)
        )
        .group_by(Invoice.review_status)
    )

    if invoice_filters:

        invoice_total_query = (
            invoice_total_query.where(*invoice_filters)
        )

        invoice_status_query = (
            invoice_status_query.where(*invoice_filters)
        )

    total_invoices = db.scalar(
        invoice_total_query
    ) or 0

    invoice_status_counts = {
        "pending": 0,
        "needs_review": 0,
        "approved": 0,
        "rejected": 0,
    }

    for status, count in db.execute(
        invoice_status_query
    ).all():

        invoice_status_counts[status] = count

    # --------------------------------------
    # FAILED VALIDATION COUNT
    # --------------------------------------

    failure_query = (
        select(
            func.count(ValidationResult.id)
        )
        .join(
            Invoice,
            ValidationResult.invoice_id == Invoice.id
        )
        .where(
            ValidationResult.passed.is_(False)
        )
    )

    if invoice_filters:

        failure_query = failure_query.where(
            *invoice_filters
        )

    failed_validation_count = db.scalar(
        failure_query
    ) or 0

    # --------------------------------------
    # MONTHLY PROCESSING TREND
    # --------------------------------------

    monthly_query = (
        select(
            Invoice.invoice_date,
            Invoice.review_status,
            func.count(Invoice.id)
        )
        .group_by(
            Invoice.invoice_date,
            Invoice.review_status
        )
    )

    if invoice_filters:

        monthly_query = monthly_query.where(
            *invoice_filters
        )

    monthly_rows = db.execute(
        monthly_query
    ).all()

    monthly_data = {}

    undated_invoice_count = 0

    for invoice_date, status, count in monthly_rows:

        if invoice_date is None:

            undated_invoice_count += count
            continue

        month_key = invoice_date.strftime("%Y-%m")

        if month_key not in monthly_data:

            monthly_data[month_key] = {
                "month": invoice_date.strftime("%B %Y"),
                "invoice_count": 0,
                "approved_count": 0,
                "review_count": 0,
            }

        monthly_data[month_key]["invoice_count"] += count

        if status == "approved":

            monthly_data[month_key]["approved_count"] += count

        if status == "needs_review":

            monthly_data[month_key]["review_count"] += count

    monthly_trend = [
        monthly_data[key]
        for key in sorted(monthly_data)
    ]

    # --------------------------------------
    # RECENT INVOICES
    # --------------------------------------

    recent_query = (
        select(Invoice)
        .options(
            selectinload(Invoice.client)
        )
        .order_by(Invoice.created_at.desc())
        .limit(10)
    )

    if invoice_filters:

        recent_query = recent_query.where(
            *invoice_filters
        )

    recent_invoices = db.scalars(
        recent_query
    ).all()

    return {

        "total_documents": total_documents,

        "total_invoices": total_invoices,

        "document_status_counts": document_status_counts,

        "invoice_status_counts": invoice_status_counts,

        "failed_validation_count": failed_validation_count,

        "monthly_trend": monthly_trend,

        "undated_invoice_count": undated_invoice_count,

        "recent_invoices": recent_invoices,

    }


# ==========================================
# 3. DASHBOARD HTML PAGE
# GET /dashboard
# ==========================================

@router.get(
    "",
    response_class=HTMLResponse
)
@router.get(
    "",
    response_class=HTMLResponse
)
def dashboard_page(
    request: Request,
    client_id: int | None = Query(None),
    financial_year_id: int | None = Query(None),
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    data = build_dashboard_data(
        db,
        user,
        client_id, # type: ignore
        financial_year_id
    )
    clients_statement = (
        select(Client)
        .join(
            ClientMembership,
            ClientMembership.client_id == Client.id
        )
        .where(
            ClientMembership.user_id == user.id,
            Client.is_active.is_(True)
        )
        .order_by(Client.name)
    )
    clients = db.scalars(
        clients_statement
        ).all()

    financial_years = []
    if client_id is not None:
        financial_years = db.scalars(
            select(FinancialYear)
            .where(FinancialYear.client_id == client_id)
            .order_by(FinancialYear.start_date.desc())
            ).all()

    

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            **data,
            "clients": clients,
            "selected_client_id": client_id,
            "selected_financial_year_id": financial_year_id,
            "current_user": user,
            "financial_years": financial_years,
        }
    )


# ==========================================
# 4. DASHBOARD JSON API
# GET /dashboard/summary
# ==========================================

@router.get("/summary")
def dashboard_summary(
    client_id: int | None = Query(None),
    financial_year_id: int | None = Query(None),
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    data = build_dashboard_data(
        db,
        user,
        client_id, # type: ignore
        financial_year_id
    )

    # Convert recent invoice objects into
    # JSON-serializable dictionaries.

    recent = []

    for invoice in data["recent_invoices"]:

        recent.append({

            "id": invoice.id,

            "invoice_number": invoice.invoice_number,

            "supplier_name": invoice.supplier_name,

            "review_status": invoice.review_status,

            "invoice_date": (
                invoice.invoice_date.isoformat()
                if invoice.invoice_date else None
            ),

            "client_name": invoice.client.name,

            "total_amount": (
                str(invoice.total_amount)
                if invoice.total_amount is not None
                else None
            ),

        })

    return {

        **{
            key: value
            for key, value in data.items()
            if key != "recent_invoices"
        },

        "recent_invoices": recent,

    }
