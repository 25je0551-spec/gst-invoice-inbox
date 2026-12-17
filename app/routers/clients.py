
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.dependencies import (
    get_current_user,
    ensure_client_access,
)
from app.models import (
    Client,
    ClientMembership,
    FinancialYear,
    StaffUser,
)
from app.schemas import (
    ClientCreate,
    ClientRead,
    FinancialYearCreate,
    FinancialYearRead,
)


router = APIRouter(
    prefix="/clients",
    tags=["Client Management"]
)


# ==========================================
# 1. CREATE CLIENT
# POST /clients
# ==========================================

@router.post(
    "",
    response_model=ClientRead,
    status_code=status.HTTP_201_CREATED
)
def create_client(
    client_data: ClientCreate,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Client creation is disabled in this MVP.
    # A separate platform-admin permission system
    # is needed before enabling global client creation.

    raise HTTPException(
        status_code=403,
        detail="Client creation is currently disabled."
    )


# ==========================================
# 2. GET ASSIGNED CLIENTS
# GET /clients
# ==========================================

@router.get(
    "",
    response_model=list[ClientRead]
)
def get_clients(
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    statement = (
        select(Client)
        .join(
            ClientMembership,
            ClientMembership.client_id == Client.id
        )
        .where(
            ClientMembership.user_id == user.id,
            Client.is_active.is_(True)
        )
        .order_by(Client.id)
    )

    clients = db.scalars(statement).all()

    return clients


# ==========================================
# 3. GET CLIENT BY ID
# GET /clients/{client_id}
# ==========================================

@router.get(
    "/{client_id}",
    response_model=ClientRead
)
def get_client(
    client_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    client = ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
    )

    return client


# ==========================================
# 4. CREATE FINANCIAL YEAR
# POST /clients/{client_id}/financial-years
# ==========================================

@router.post(
    "/{client_id}/financial-years",
    response_model=FinancialYearRead,
    status_code=status.HTTP_201_CREATED
)
def create_financial_year(
    client_id: int,
    year_data: FinancialYearCreate,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Only an admin assigned to this client
    # can create its financial years.

    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id,
        allowed_roles={"admin"}
    )

    new_year = FinancialYear(
        client_id=client_id,
        label=year_data.label,
        start_date=year_data.start_date,
        end_date=year_data.end_date
    )

    db.add(new_year)

    try:
        db.commit()
        db.refresh(new_year)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "This financial year already exists "
                "for this client"
            )
        )

    return new_year


# ==========================================
# 5. GET FINANCIAL YEARS
# GET /clients/{client_id}/financial-years
# ==========================================

@router.get(
    "/{client_id}/financial-years",
    response_model=list[FinancialYearRead]
)
def get_financial_years(
    client_id: int,
    user: StaffUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ensure_client_access(
        db=db,
        user=user,
        client_id=client_id
    )

    statement = (
        select(FinancialYear)
        .where(FinancialYear.client_id == client_id)
        .order_by(FinancialYear.start_date)
    )

    financial_years = db.scalars(statement).all()

    return financial_years
