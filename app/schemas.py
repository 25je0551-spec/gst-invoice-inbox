
from datetime import date
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator
from decimal import Decimal
from typing import Any

# ==========================================
# CLIENT SCHEMAS
# ==========================================

class ClientCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=150
    )

    gstin: str | None = Field(
        default=None,
        min_length=15,
        max_length=15
    )


class ClientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    gstin: str | None
    is_active: bool


# ==========================================
# FINANCIAL YEAR SCHEMAS
# ==========================================

class FinancialYearCreate(BaseModel):
    label: str = Field(
        min_length=4,
        max_length=9
    )

    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError(
                "Financial year end date cannot be "
                "before its start date"
            )

        return self


class FinancialYearRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    label: str
    start_date: date
    end_date: date


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    financial_year_id: int
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256: str
    status: str
    uploaded_at: datetime


class ExtractedInvoiceData(BaseModel):

    supplier_name: str | None = None
    supplier_gstin: str | None = None
    recipient_gstin: str | None = None

    invoice_number: str | None = None
    invoice_date: date | None = None

    place_of_supply_state_code: str | None = None

    taxable_value: Decimal | None = None

    cgst_amount: Decimal | None = None
    sgst_amount: Decimal | None = None
    igst_amount: Decimal | None = None
    cess_amount: Decimal | None = None

    total_amount: Decimal | None = None

    description: str | None = None
    hsn_sac: str | None = None

    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    line_items: list[ExtractedLineItem] = Field(
        default_factory=list
        )


class InvoiceLineItemRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    hsn_sac: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    taxable_value: Decimal | None
    cgst_rate: Decimal | None
    sgst_rate: Decimal | None
    igst_rate: Decimal | None
    total_tax: Decimal | None


class InvoiceRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    client_id: int
    financial_year_id: int

    supplier_name: str | None
    supplier_gstin: str | None
    recipient_gstin: str | None

    invoice_number: str | None
    invoice_date: date | None

    place_of_supply_state_code: str | None

    taxable_value: Decimal | None
    cgst_amount: Decimal | None
    sgst_amount: Decimal | None
    igst_amount: Decimal | None
    cess_amount: Decimal | None
    total_amount: Decimal | None

    review_status: str
    extraction_method: str | None

    line_items: list[InvoiceLineItemRead] = Field(default_factory=list)
    validation_results: list[ValidationResultRead] = Field(
        default_factory=list
        )


class ExtractedLineItem(BaseModel):

    description: str | None = None
    hsn_sac: str | None = None

    quantity: Decimal | None = None
    unit_price: Decimal | None = None

    taxable_value: Decimal | None = None

    cgst_rate: Decimal | None = None
    sgst_rate: Decimal | None = None
    igst_rate: Decimal | None = None

    total_tax: Decimal | None = None



class ValidationResultRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    severity: str
    passed: bool
    message: str
    details: dict[str, Any]
    checked_at: datetime


class InvoiceReviewUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    supplier_name: str | None = Field(
        default=None,
        max_length=200
    )

    supplier_gstin: str | None = Field(
        default=None,
        min_length=15,
        max_length=15
    )

    recipient_gstin: str | None = Field(
        default=None,
        min_length=15,
        max_length=15
    )

    invoice_number: str | None = Field(
        default=None,
        max_length=100
    )

    invoice_date: date | None = None

    place_of_supply_state_code: str | None = Field(
        default=None,
        min_length=2,
        max_length=2
    )

    taxable_value: Decimal | None = None

    cgst_amount: Decimal | None = None

    sgst_amount: Decimal | None = None

    igst_amount: Decimal | None = None

    cess_amount: Decimal | None = None

    total_amount: Decimal | None = None
