
from pathlib import Path
from fastapi import Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import selectinload
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
from app.models import (
    Client,
    ClientMembership,
    Document,
    FinancialYear,
    StaffUser,
)
from app.schemas import DocumentRead
from app.services.file_storage import (
    BASE_DIR,
    save_document_upload,
)


router = APIRouter(
    prefix="/clients",
    tags=["Document Management"]
)

MAX_FILES_PER_BATCH = 20

templates = Jinja2Templates(
    directory=str(BASE_DIR / "app" / "templates")
)
# ==========================================
# CHECK CLIENT ACCESS AND FINANCIAL YEAR
# ==========================================

def verify_client_and_year(
    client_id: int,
    financial_year_id: int,
    user: StaffUser,
    db: Session
):
    # First, confirm that this user belongs to the client.
    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
    )

    # Then, confirm that the financial year belongs to that client.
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


# ==========================================
# SAVE DOCUMENT RECORDS
# ==========================================

async def process_uploads(
    files: list[UploadFile],
    client_id: int,
    financial_year_id: int,
    user: StaffUser,
    db: Session
):

    if not files:
        raise HTTPException(
            status_code=400,
            detail="Please upload at least one document."
        )

    if len(files) > MAX_FILES_PER_BATCH:
        raise HTTPException(
            status_code=413,
            detail="Maximum 20 files allowed per batch."
        )

    verify_client_and_year(
        client_id,
        financial_year_id,
        user,
        db
    )

    target_dir = (
        BASE_DIR
        / "storage"
        / "uploads"
        / str(client_id)
        / str(financial_year_id)
    )

    saved_paths: list[Path] = []
    documents: list[Document] = []

    try:

        for uploaded_file in files:

            file_data = await save_document_upload(
                uploaded_file,
                target_dir
            )

            saved_paths.append(file_data["absolute_path"])

            document = Document(
                client_id=client_id,
                financial_year_id=financial_year_id,
                original_filename=file_data["original_filename"],
                stored_path=file_data["stored_path"],
                mime_type=file_data["mime_type"],
                file_size_bytes=file_data["file_size_bytes"],
                sha256=file_data["sha256"],
                status="uploaded",

                # Record which staff member uploaded the document.
                uploaded_by_id=user.id
            )

            db.add(document)
            documents.append(document)

        db.commit()

        for document in documents:
            db.refresh(document)

        return documents

    except Exception:

        db.rollback()

        # Remove files if the database transaction fails.
        for path in saved_paths:
            path.unlink(missing_ok=True)

        raise


# ==========================================
# 1. SINGLE DOCUMENT UPLOAD
# ==========================================

@router.post(
    "/{client_id}/financial-years/{financial_year_id}/documents",
    response_model=DocumentRead,
    status_code=status.HTTP_201_CREATED
)
async def upload_document(
    client_id: int,
    financial_year_id: int,
    file: UploadFile = File(...),
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    documents = await process_uploads(
        [file],
        client_id,
        financial_year_id,
        user,
        db
    )

    return documents[0]


# ==========================================
# 2. BULK DOCUMENT UPLOAD
# ==========================================

@router.post(
    "/{client_id}/financial-years/{financial_year_id}/documents/bulk",
    response_model=list[DocumentRead],
    status_code=status.HTTP_201_CREATED
)
async def upload_multiple_documents(
    client_id: int,
    financial_year_id: int,
    files: list[UploadFile] = File(...),
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    return await process_uploads(
        files,
        client_id,
        financial_year_id,
        user,
        db
    )


# ==========================================
# 3. LIST CLIENT DOCUMENTS
# ==========================================

@router.get(
    "/{client_id}/financial-years/{financial_year_id}/documents",
    response_model=list[DocumentRead]
)
def list_documents(
    client_id: int,
    financial_year_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    verify_client_and_year(
        client_id,
        financial_year_id,
        user,
        db
    )

    statement = (
        select(Document)
        .where(
            Document.client_id == client_id,
            Document.financial_year_id == financial_year_id
        )
        .order_by(Document.uploaded_at.desc())
    )

    return db.scalars(statement).all()


# ==========================================
# 4. BROWSER UPLOAD PAGE
# ==========================================

@router.get("/documents/upload", response_class=HTMLResponse)
def upload_page(
    request: Request,
    uploaded: int | None = None,
    client_id: int | None = None,
    financial_year_id: int | None = None,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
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
        .options(selectinload(Client.financial_years))
        .order_by(Client.name)
    )

    clients = db.scalars(
        clients_statement
    ).unique().all()

    selected_workspace = ""

    if client_id is not None and financial_year_id is not None:
        selected_workspace = f"{client_id}:{financial_year_id}"

    return templates.TemplateResponse(
        request=request,
        name="upload.html",
        context={
            "clients": clients,
            "current_user": user,
            "uploaded": uploaded,
            "selected_workspace": selected_workspace,
        }
    )


# ==========================================
# 5. BROWSER BULK UPLOAD
# ==========================================

@router.post("/documents/upload")
async def upload_from_browser(
    request: Request,
    client_id: int = Form(...),
    financial_year_id: int = Form(...),
    files: list[UploadFile] = File(...),
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    documents = await process_uploads(
        files=files,
        client_id=client_id,
        financial_year_id=financial_year_id,
        user=user,
        db=db,
    )

    return RedirectResponse(
        url=(
            f"/clients/documents/upload?uploaded={len(documents)}"
            f"&client_id={client_id}"
            f"&financial_year_id={financial_year_id}"
        ),
        status_code=303,
    )

# ==========================================
# 6. BROWSER INVOICE INBOX
# GET /clients/documents/inbox
# ==========================================

@router.get("/documents/inbox", response_class=HTMLResponse)
def document_inbox(
    request: Request,
    client_id: int | None = None,
    financial_year_id: int | None = None,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Get only clients assigned to the logged-in user.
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
        .options(selectinload(Client.financial_years))
        .order_by(Client.name)
    )

    clients = db.scalars(
        clients_statement
    ).unique().all()

    # Restrict the inbox to the user's assigned clients.
    authorized_clients = (
        select(ClientMembership.client_id)
        .where(ClientMembership.user_id == user.id)
    )

    documents_statement = (
        select(Document)
        .options(
            selectinload(Document.client),
            selectinload(Document.invoice),
        )
        .where(
            Document.client_id.in_(authorized_clients)
        )
        .order_by(Document.uploaded_at.desc())
        .limit(100)
    )

    if client_id is not None:
        ensure_client_access(
            db=db,
            user=user,
            client_id=client_id,
        )

        documents_statement = documents_statement.where(
            Document.client_id == client_id
        )

    if financial_year_id is not None:
        if client_id is None:
            raise HTTPException(
                status_code=400,
                detail="Client ID is required for financial-year filtering.",
            )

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

        documents_statement = documents_statement.where(
            Document.financial_year_id == financial_year_id
        )

    documents = db.scalars(
        documents_statement
    ).all()

    financial_years = []

    if client_id is not None:
        financial_years = db.scalars(
            select(FinancialYear)
            .where(FinancialYear.client_id == client_id)
            .order_by(FinancialYear.start_date.desc())
        ).all()

    selected_workspace = ""

    if client_id is not None and financial_year_id is not None:
        selected_workspace = f"{client_id}:{financial_year_id}"

    return templates.TemplateResponse(
        request=request,
        name="document_inbox.html",
        context={
            "documents": documents,
            "clients": clients,
            "financial_years": financial_years,
            "current_user": user,
            "selected_client_id": client_id,
            "selected_financial_year_id": financial_year_id,
            "selected_workspace": selected_workspace,
        },
    )