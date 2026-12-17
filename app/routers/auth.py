from pathlib import Path

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import StaffUser
from app.security import verify_password
from app.dependencies import get_current_user


router = APIRouter(prefix="/auth", tags=["Authentication"])

templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parents[1] / "templates")
)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


def authenticate_user(
    db: Session,
    email: str,
    password: str,
) -> StaffUser | None:
    email = email.strip().lower()

    user = db.scalar(
        select(StaffUser).where(StaffUser.email == email)
    )

    if (
        user is None
        or not user.is_active
        or not user.password_hash
        or not verify_password(password, user.password_hash)
    ):
        return None

    return user


# Browser login page
@router.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    db: Session = Depends(get_db),
):
    # If the user already has a valid session, go to dashboard.
    user_id = request.session.get("user_id")

    if user_id is not None:
        user = db.get(StaffUser, user_id)

        if user and user.is_active:
            return RedirectResponse(
                url="/dashboard",
                status_code=303,
            )

        request.session.clear()

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "error": None,
            "email": "",
        },
    )


# Browser login form submission
@router.post("/login-page", response_class=HTMLResponse)
def login_form(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    email = email.strip().lower()

    user = authenticate_user(
        db=db,
        email=email,
        password=password,
    )

    if user is None:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Invalid email or password.",
                "email": email,
            },
            status_code=401,
        )

    request.session.clear()
    request.session["user_id"] = user.id

    return RedirectResponse(
        url="/dashboard",
        status_code=303,
    )


# Existing JSON login API — preserved for API clients
@router.post("/login")
def login_api(
    data: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user = authenticate_user(
        db=db,
        email=data.email,
        password=data.password,
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    request.session.clear()
    request.session["user_id"] = user.id

    return {
        "message": "Login successful",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
        },
    }


@router.get("/me")
def get_my_account(
    user: StaffUser = Depends(get_current_user),
):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "is_active": user.is_active,
    }


# Browser logout
@router.post("/logout-page")
def logout_page(request: Request):
    request.session.clear()

    return RedirectResponse(
        url="/auth/login",
        status_code=303,
    )


# Existing JSON logout API — preserved
@router.post("/logout")
def logout_api(request: Request):
    request.session.clear()

    return {
        "message": "Logged out successfully"
    }