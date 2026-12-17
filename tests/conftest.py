
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app import models
from app.main import app
from app.security import hash_password


# ==========================================
# 1. TEMPORARY TEST DATABASE
# ==========================================

@pytest.fixture
def db_session():

    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=test_engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


# ==========================================
# 2. FASTAPI TEST CLIENT
# ==========================================

@pytest.fixture
def test_client(db_session):

    def override_get_db():
        yield db_session

    previous_override = app.dependency_overrides.get(get_db)

    app.dependency_overrides[get_db] = override_get_db

    # Do not use a TestClient context manager here.
    # That would run the application's lifespan, which
    # creates tables on the real application engine.
    client = TestClient(app)

    try:
        yield client
    finally:
        client.close()

        if previous_override is not None:
            app.dependency_overrides[get_db] = previous_override
        else:
            app.dependency_overrides.pop(get_db, None)


# ==========================================
# 3. TWO CLIENTS AND TWO STAFF USERS
# ==========================================

@pytest.fixture
def seeded_data(db_session):

    # Create two separate clients.
    client_a = models.Client(
        name="Test Client A",
        gstin="09ABCDE1234F1ZY",
        is_active=True,
    )

    client_b = models.Client(
        name="Test Client B",
        gstin="27ABCDE1234F1Z5",
        is_active=True,
    )

    # Create two separate staff users.
    user_a = models.StaffUser(
        full_name="Test User A",
        email="usera@test.com",
        password_hash=hash_password("TestPassword123!"),
        is_active=True,
    )

    user_b = models.StaffUser(
        full_name="Test User B",
        email="userb@test.com",
        password_hash=hash_password("TestPassword123!"),
        is_active=True,
    )

    db_session.add_all([
        client_a,
        client_b,
        user_a,
        user_b,
    ])

    db_session.flush()

    # Assign each user to only their own client.
    membership_a = models.ClientMembership(
        client_id=client_a.id,
        user_id=user_a.id,
        role="admin",
    )

    membership_b = models.ClientMembership(
        client_id=client_b.id,
        user_id=user_b.id,
        role="admin",
    )

    # Give each client a separate financial year.
    financial_year_a = models.FinancialYear(
        client_id=client_a.id,
        label="2026-27",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
    )

    financial_year_b = models.FinancialYear(
        client_id=client_b.id,
        label="2026-27",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
    )

    db_session.add_all([
        membership_a,
        membership_b,
        financial_year_a,
        financial_year_b,
    ])

    db_session.commit()

    return {
        "client_a": client_a,
        "client_b": client_b,
        "user_a": user_a,
        "user_b": user_b,
        "financial_year_a": financial_year_a,
        "financial_year_b": financial_year_b,
    }


# ==========================================
# 4. AUTHENTICATED TEST CLIENTS
# ==========================================

@pytest.fixture
def authenticated_client_a(test_client, seeded_data):

    response = test_client.post(
        "/auth/login",
        json={
            "email": "usera@test.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200

    return test_client


@pytest.fixture
def authenticated_client_b(test_client, seeded_data):

    response = test_client.post(
        "/auth/login",
        json={
            "email": "userb@test.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200

    return test_client
