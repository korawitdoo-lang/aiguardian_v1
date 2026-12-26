"""Safe Production Admin Bootstrap Script (creates RBAC + initial project_owner).

Never hardcodes passwords. Reads ADMIN_* environment variables or prompts securely.
Usage on Railway:
    alembic upgrade head
    ADMIN_EMAIL=owner@stdproduction.co.th ADMIN_PASSWORD=<strong-pw> python -m app.scripts.create_admin
"""

import getpass
import os
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import Role, User
from app.services.rbac_service import seed_default_rbac


def main() -> None:
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    if not email:
        email = input("Admin email (e.g. owner@stdproduction.co.th): ").strip().lower()
    if not email or "@" not in email:
        print("ERROR: Valid ADMIN_EMAIL is required.", file=sys.stderr)
        sys.exit(1)

    password = os.getenv("ADMIN_PASSWORD", "")
    if not password:
        password = getpass.getpass("Admin password (min 10 chars): ")
    if len(password) < 10:
        print("ERROR: Password must be at least 10 characters.", file=sys.stderr)
        sys.exit(1)

    emp_id = os.getenv("ADMIN_EMPLOYEE_ID", "EMP-001").strip()
    emp_name = os.getenv("ADMIN_NAME", "Project Owner").strip()
    department = os.getenv("ADMIN_DEPARTMENT", "IT Executive").strip()
    position = os.getenv("ADMIN_POSITION", "IT Director").strip()

    with SessionLocal() as db:
        seed_default_rbac(db)
        po_role = db.execute(select(Role).where(Role.code == "project_owner")).scalar_one()

        existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing is not None:
            print(f"Admin account already exists for {email} (role_id={existing.role_id}). No changes made.")
            return

        user = User(
            employee_id=emp_id,
            employee_name=emp_name,
            department=department,
            position=position,
            email=email,
            password_hash=hash_password(password),
            role_id=po_role.id,
            account_status="active",
        )
        db.add(user)
        db.commit()
        print(f"Created project_owner account: {email} ({emp_id})")


if __name__ == "__main__":
    main()
