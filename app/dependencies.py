
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Client,
    ClientMembership,
    Document,
    FinancialYear,
    Invoice,
    StaffUser,
)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> StaffUser:
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in first.",
        )

    user = db.get(StaffUser, user_id)

    if user is None or not user.is_active:
        request.session.clear()
        raise HTTPException(
            status_code=401,
            detail="Invalid or inactive user session.",
        )

    return user


def ensure_client_access(
    db: Session,
    user: StaffUser,
    client_id: int,
    allowed_roles: set[str] | None = None,
) -> Client:
    """Check that the user belongs to the requested active client."""

    client = db.get(Client, client_id)

    if client is None or not client.is_active:
        raise HTTPException(
            status_code=404,
            detail="Client not found.",
        )

    membership = db.scalar(
        select(ClientMembership).where(
            ClientMembership.client_id == client_id,
            ClientMembership.user_id == user.id,
        )
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Client not found.",
        )

    if (
        allowed_roles is not None
        and membership.role not in allowed_roles
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission for this action.",
        )

    return client


def ensure_financial_year_access(
    db: Session,
    user: StaffUser,
    client_id: int,
    financial_year_id: int,
) -> FinancialYear:
    """Check client membership and financial-year ownership."""

    ensure_client_access(db, user, client_id)

    financial_year = db.scalar(
        select(FinancialYear).where(
            FinancialYear.id == financial_year_id,
            FinancialYear.client_id == client_id,
        )
    )

    if financial_year is None:
        raise HTTPException(
            status_code=404,
            detail="Financial year not found for this client.",
        )

    return financial_year


def get_authorized_document(
    db: Session,
    user: StaffUser,
    document_id: int,
) -> Document:
    """Load a document only if the user can access its client."""

    document = db.get(Document, document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    ensure_client_access(db, user, document.client_id)

    return document


def get_authorized_invoice(
    db: Session,
    user: StaffUser,
    invoice_id: int,
) -> Invoice:
    """Load an invoice only if the user can access its client."""

    invoice = db.get(Invoice, invoice_id)

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Invoice not found.",
        )

    ensure_client_access(db, user, invoice.client_id)

    return invoice
