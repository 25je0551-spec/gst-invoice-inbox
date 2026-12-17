from fastapi.responses import RedirectResponse
from contextlib import asynccontextmanager
import os

from starlette.middleware.sessions import SessionMiddleware
from app.security import get_session_secret
from app.routers import auth
from fastapi import FastAPI
from app.routers import documents
from app.database import Base, engine
from app import models
from app.routers import clients, documents, invoices
from app.routers import (
    clients,
    documents,
    invoices,
    review,
    exports,
    dashboard
)

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Create tables if they do not exist
    Base.metadata.create_all(bind=engine)

    yield


app = FastAPI(
    title="GST Invoice Inbox",
    description="Multi-client GST invoice processing system",
    version="0.1.0",
    lifespan=lifespan
)
app.add_middleware(
    SessionMiddleware,
    secret_key=get_session_secret(),
    session_cookie="gst_inbox_session",
    max_age=8 * 60 * 60,
    same_site="lax",
    https_only=os.getenv("SESSION_HTTPS_ONLY", "false").lower() == "true",
)


# Register API routers
app.include_router(clients.router)
app.include_router(documents.router)
app.include_router(invoices.router)
app.include_router(review.router)
app.include_router(exports.router)
app.include_router(dashboard.router)
app.include_router(auth.router)
@app.get("/")
def home():
    return RedirectResponse(
        url="/auth/login",
        status_code=303
    )


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
