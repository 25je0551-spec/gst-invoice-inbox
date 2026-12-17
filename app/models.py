
from __future__ import annotations
from decimal import Decimal
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now():
    return datetime.now(timezone.utc)


# --------------------------------------------------
# 1. CLIENT
# --------------------------------------------------

class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    gstin: Mapped[str | None] = mapped_column(
        String(15), nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    financial_years: Mapped[list[FinancialYear]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan"
    )

    memberships: Mapped[list[ClientMembership]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan"
    )

    documents: Mapped[list[Document]] = relationship(
        back_populates="client"
    )

    invoices: Mapped[list[Invoice]] = relationship(
        back_populates="client"
    )


# --------------------------------------------------
# 2. FINANCIAL YEAR
# --------------------------------------------------

class FinancialYear(Base):
    __tablename__ = "financial_years"

    __table_args__ = (
        UniqueConstraint(
            "client_id",
            "label",
            name="uq_client_financial_year"
        ),
        CheckConstraint(
            "end_date >= start_date",
            name="ck_financial_year_dates"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id"),
        nullable=False,
        index=True
    )

    label: Mapped[str] = mapped_column(
        String(9), nullable=False
    )

    start_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    end_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    client: Mapped[Client] = relationship(
        back_populates="financial_years"
    )

    documents: Mapped[list[Document]] = relationship(
        back_populates="financial_year"
    )

    invoices: Mapped[list[Invoice]] = relationship(
        back_populates="financial_year"
    )


# --------------------------------------------------
# 3. STAFF USER
# --------------------------------------------------

class StaffUser(Base):
    __tablename__ = "staff_users"

    id: Mapped[int] = mapped_column(primary_key=True)

    full_name: Mapped[str] = mapped_column(
        String(120), nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )

    password_hash: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    memberships: Mapped[list[ClientMembership]] = relationship(
        back_populates="staff_user",
        cascade="all, delete-orphan"
    )


# --------------------------------------------------
# 4. CLIENT MEMBERSHIP
# --------------------------------------------------

class ClientMembership(Base):
    __tablename__ = "client_memberships"

    __table_args__ = (
        UniqueConstraint(
            "client_id",
            "user_id",
            name="uq_client_staff_membership"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id"),
        nullable=False
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("staff_users.id"),
        nullable=False
    )

    role: Mapped[str] = mapped_column(
        String(30), default="staff", nullable=False
    )

    client: Mapped[Client] = relationship(
        back_populates="memberships"
    )

    staff_user: Mapped[StaffUser] = relationship(
        back_populates="memberships"
    )


# --------------------------------------------------
# 5. DOCUMENT
# --------------------------------------------------

class Document(Base):
    __tablename__ = "documents"

    __table_args__ = (
        CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_document_file_size"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id"),
        nullable=False,
        index=True
    )

    financial_year_id: Mapped[int] = mapped_column(
        ForeignKey("financial_years.id"),
        nullable=False,
        index=True
    )

    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    stored_path: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    mime_type: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    sha256: Mapped[str] = mapped_column(
        String(64), index=True, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="uploaded", nullable=False
    )

    uploaded_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("staff_users.id"),
        nullable=True
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    client: Mapped[Client] = relationship(
        back_populates="documents"
    )

    financial_year: Mapped[FinancialYear] = relationship(
        back_populates="documents"
    )

    uploaded_by: Mapped[StaffUser | None] = relationship(
        foreign_keys=[uploaded_by_id]
    )

    invoice: Mapped[Invoice | None] = relationship(
        back_populates="document",
        uselist=False
    )


# --------------------------------------------------
# 6. INVOICE
# --------------------------------------------------

class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(primary_key=True)

    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id"),
        unique=True,
        nullable=False
    )

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id"),
        nullable=False,
        index=True
    )

    financial_year_id: Mapped[int] = mapped_column(
        ForeignKey("financial_years.id"),
        nullable=False,
        index=True
    )

    supplier_name: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    supplier_gstin: Mapped[str | None] = mapped_column(
        String(15), nullable=True, index=True
    )

    recipient_gstin: Mapped[str | None] = mapped_column(
        String(15), nullable=True
    )

    invoice_number: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    invoice_date: Mapped[date | None] = mapped_column(
        Date, nullable=True
    )

    place_of_supply_state_code: Mapped[str | None] = mapped_column(
        String(2), nullable=True
    )

    taxable_value: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    cgst_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    sgst_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    igst_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    cess_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    total_amount: Mapped[float | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    review_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )

    extraction_method: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    extraction_confidence: Mapped[float | None] = mapped_column(
        Numeric(5, 4), nullable=True
    )

    raw_extracted_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False
    )

    document: Mapped[Document] = relationship(
        back_populates="invoice"
    )

    client: Mapped[Client] = relationship(
        back_populates="invoices"
    )

    financial_year: Mapped[FinancialYear] = relationship(
        back_populates="invoices"
    )

    line_items: Mapped[list[InvoiceLineItem]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan"
    )

    validation_results: Mapped[list[ValidationResult]] = relationship(
        back_populates="invoice",
        cascade="all, delete-orphan"
    )


# Index for duplicate invoice lookup.
# Duplicate records are allowed so they can be flagged for review.

Index(
    "ix_invoice_duplicate_lookup",
    Invoice.client_id,
    Invoice.financial_year_id,
    Invoice.supplier_gstin,
    Invoice.invoice_number
)


# --------------------------------------------------
# 7. INVOICE LINE ITEM
# --------------------------------------------------

class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id: Mapped[int] = mapped_column(primary_key=True)

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=False,
        index=True
    )

    description: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    hsn_sac: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    quantity: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 3), nullable=True
    )

    unit: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    unit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    taxable_value: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    cgst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )

    sgst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )

    igst_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )

    total_tax: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2), nullable=True
    )

    invoice: Mapped[Invoice] = relationship(
        back_populates="line_items"
    )


# --------------------------------------------------
# 8. VALIDATION RESULT
# --------------------------------------------------

class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[int] = mapped_column(primary_key=True)

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=False,
        index=True
    )

    rule_code: Mapped[str] = mapped_column(
        String(60), nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(20), default="error", nullable=False
    )

    passed: Mapped[bool] = mapped_column(
        Boolean, nullable=False
    )

    message: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    details: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )

    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    invoice: Mapped[Invoice] = relationship(
        back_populates="validation_results"
    )


# --------------------------------------------------
# 9. AUDIT LOG
# --------------------------------------------------

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)

    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id"),
        nullable=False,
        index=True
    )

    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("staff_users.id"),
        nullable=True
    )

    invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoices.id"),
        nullable=True
    )

    entity_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    entity_id: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    action: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    field_name: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    old_value: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    new_value: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False
    )

    actor: Mapped[StaffUser | None] = relationship(
        foreign_keys=[actor_user_id]
    )
