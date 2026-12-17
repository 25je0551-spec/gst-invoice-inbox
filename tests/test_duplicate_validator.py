
import pytest

from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import (
    Client,
    FinancialYear,
    Document,
    Invoice,
)

from app.services.duplicate_validator import (
    validate_duplicate_invoice
)


@pytest.fixture
def db_session(tmp_path):

    database_path = tmp_path / "test_duplicates.db"

    engine = create_engine(
        f"sqlite:///{database_path}"
    )

    Base.metadata.create_all(bind=engine)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
    )

    db = TestSession()

    yield db

    db.close()

    Base.metadata.drop_all(bind=engine)

    engine.dispose()


def create_client(db, name):

    client = Client(
        name=name
    )

    db.add(client)
    db.flush()

    return client


def create_financial_year(db, client_id, label="2026-27"):

    year = FinancialYear(
        client_id=client_id,
        label=label,
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31)
    )

    db.add(year)
    db.flush()

    return year


def create_invoice(
    db,
    client_id,
    financial_year_id,
    invoice_number="INV-001",
    supplier_gstin="09ABCDE1234F1ZY"
):

    document = Document(

        client_id=client_id,

        financial_year_id=financial_year_id,

        original_filename="sample.pdf",

        stored_path="storage/sample.pdf",

        mime_type="application/pdf",

        file_size_bytes=1000,

        sha256="a" * 64,

        status="uploaded"
    )

    db.add(document)
    db.flush()

    invoice = Invoice(

        document_id=document.id,

        client_id=client_id,

        financial_year_id=financial_year_id,

        supplier_gstin=supplier_gstin,

        invoice_number=invoice_number,

        review_status="pending"
    )

    db.add(invoice)
    db.flush()

    return invoice


def get_finding(results):

    return results[0]


# ==========================================
# 1. FIRST INVOICE IS NOT A DUPLICATE
# ==========================================

def test_first_invoice_is_not_duplicate(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    invoice = create_invoice(
        db_session,
        client.id,
        year.id
    )

    results = validate_duplicate_invoice(
        db_session,
        invoice
    )

    result = get_finding(results)

    assert result["passed"] is True

    assert (
        result["rule_code"]
        == "DUPLICATE_INVOICE_CHECK"
    )


# ==========================================
# 2. SAME INVOICE IS FLAGGED
# ==========================================

def test_duplicate_invoice_detected(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    original = create_invoice(
        db_session,
        client.id,
        year.id
    )

    duplicate = create_invoice(
        db_session,
        client.id,
        year.id
    )

    results = validate_duplicate_invoice(
        db_session,
        duplicate
    )

    result = get_finding(results)

    assert result["passed"] is False

    assert (
        result["rule_code"]
        == "DUPLICATE_INVOICE"
    )

    assert (
        result["details"]["original_invoice_id"]
        == original.id
    )


# ==========================================
# 3. DIFFERENT CLIENT = NOT DUPLICATE
# ==========================================

def test_different_client_not_duplicate(db_session):

    client_a = create_client(
        db_session,
        "ABC Traders"
    )

    client_b = create_client(
        db_session,
        "XYZ Traders"
    )

    year_a = create_financial_year(
        db_session,
        client_a.id
    )

    year_b = create_financial_year(
        db_session,
        client_b.id
    )

    create_invoice(
        db_session,
        client_a.id,
        year_a.id
    )

    second_invoice = create_invoice(
        db_session,
        client_b.id,
        year_b.id
    )

    results = validate_duplicate_invoice(
        db_session,
        second_invoice
    )

    assert get_finding(results)["passed"] is True


# ==========================================
# 4. DIFFERENT FINANCIAL YEAR = NOT DUPLICATE
# ==========================================

def test_different_financial_year_not_duplicate(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year_one = create_financial_year(
        db_session,
        client.id,
        "2025-26"
    )

    year_two = create_financial_year(
        db_session,
        client.id,
        "2026-27"
    )

    create_invoice(
        db_session,
        client.id,
        year_one.id
    )

    second_invoice = create_invoice(
        db_session,
        client.id,
        year_two.id
    )

    results = validate_duplicate_invoice(
        db_session,
        second_invoice
    )

    assert get_finding(results)["passed"] is True


# ==========================================
# 5. DIFFERENT INVOICE NUMBER = NOT DUPLICATE
# ==========================================

def test_different_invoice_number_not_duplicate(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    create_invoice(
        db_session,
        client.id,
        year.id,
        invoice_number="INV-001"
    )

    second_invoice = create_invoice(
        db_session,
        client.id,
        year.id,
        invoice_number="INV-002"
    )

    results = validate_duplicate_invoice(
        db_session,
        second_invoice
    )

    assert get_finding(results)["passed"] is True


# ==========================================
# 6. CASE AND WHITESPACE NORMALIZATION
# ==========================================

def test_normalized_identifiers_detect_duplicate(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    create_invoice(
        db_session,
        client.id,
        year.id,
        invoice_number="INV-001",
        supplier_gstin="09ABCDE1234F1ZY"
    )

    duplicate = create_invoice(
        db_session,
        client.id,
        year.id,
        invoice_number=" inv - 001 ",
        supplier_gstin="09 abcde1234f1zy"
    )

    results = validate_duplicate_invoice(
        db_session,
        duplicate
    )

    assert get_finding(results)["passed"] is False


# ==========================================
# 7. MISSING GSTIN
# ==========================================

def test_missing_supplier_gstin(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    invoice = create_invoice(
        db_session,
        client.id,
        year.id,
        supplier_gstin=None # type: ignore
    )

    results = validate_duplicate_invoice(
        db_session,
        invoice
    )

    result = get_finding(results)

    assert result["passed"] is False

    assert result["severity"] == "warning"


# ==========================================
# 8. MISSING INVOICE NUMBER
# ==========================================

def test_missing_invoice_number(db_session):

    client = create_client(
        db_session,
        "ABC Traders"
    )

    year = create_financial_year(
        db_session,
        client.id
    )

    invoice = create_invoice(
        db_session,
        client.id,
        year.id,
        invoice_number=None # type: ignore
    )

    results = validate_duplicate_invoice(
        db_session,
        invoice
    )

    result = get_finding(results)

    assert result["passed"] is False

    assert result["severity"] == "warning"
