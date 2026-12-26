"""Pytest fixtures using an isolated in-memory SQLite database for Phase 2 security tests."""

import os
from collections.abc import Generator

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

# Configure test env BEFORE importing app modules
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ["FIELD_ENCRYPTION_KEY"] = Fernet.generate_key().decode("utf-8")
os.environ["RATE_LIMIT_LOGIN_PER_MIN"] = "100"
os.environ["RATE_LIMIT_API_PER_MIN"] = "500"

from app.core import database  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.middleware.rate_limit import rate_limiter  # noqa: E402
from app.models import Base, Role, User  # noqa: E402
from app.services.rbac_service import seed_default_rbac  # noqa: E402

get_settings.cache_clear()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    test_engine = database.build_engine("sqlite:///:memory:")
    TestingSession = sessionmaker(bind=test_engine, autocommit=False, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    original_session_local = database.SessionLocal
    database.SessionLocal = TestingSession
    rate_limiter.reset()

    db = TestingSession()
    seed_default_rbac(db)

    roles = {r.code: r for r in db.execute(select(Role)).scalars().all()}
    users = [
        User(
            employee_id="EMP-001",
            employee_name="Project Owner",
            department="IT Executive",
            position="IT Director",
            email="owner@stdproduction.co.th",
            password_hash=hash_password("OwnerStrong!2026"),
            role_id=roles["project_owner"].id,
            account_status="active",
        ),
        User(
            employee_id="EMP-002",
            employee_name="IT Admin",
            department="IT",
            position="System Admin",
            email="itadmin@stdproduction.co.th",
            password_hash=hash_password("AdminStrong!2026"),
            role_id=roles["it_admin"].id,
            account_status="active",
        ),
        User(
            employee_id="EMP-003",
            employee_name="Standard Employee",
            department="Operations",
            position="Staff",
            email="emp@stdproduction.co.th",
            password_hash=hash_password("EmpStrong!2026"),
            role_id=roles["employee"].id,
            account_status="active",
        ),
        User(
            employee_id="EMP-004",
            employee_name="Internal Auditor",
            department="Compliance",
            position="Auditor",
            email="auditor@stdproduction.co.th",
            password_hash=hash_password("AuditStrong!2026"),
            role_id=roles["auditor"].id,
            account_status="active",
        ),
    ]
    db.add_all(users)
    db.commit()

    try:
        yield db
    finally:
        db.close()
        database.SessionLocal = original_session_local
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[database.get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
