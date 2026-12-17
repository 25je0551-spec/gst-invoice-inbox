
from getpass import getpass

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Client, ClientMembership, StaffUser
from app.security import hash_password


def main():
    db = SessionLocal()

    try:
        print("\n===== CREATE STAFF ACCOUNT =====\n")

        full_name = input("Full name: ").strip()
        email = input("Email: ").strip().lower()

        if not full_name or not email or "@" not in email:
            print("Invalid name or email.")
            return

        existing_user = db.scalar(
            select(StaffUser).where(StaffUser.email == email)
        )

        if existing_user:
            print("A staff account with this email already exists.")
            return

        clients = db.scalars(
            select(Client).where(Client.is_active.is_(True))
        ).all()

        if not clients:
            print("No active clients found. Create a client first.")
            return

        print("\nAvailable clients:")
        for client in clients:
            print(f"{client.id}: {client.name}")

        try:
            client_id = int(input("\nEnter client ID: ").strip())
        except ValueError:
            print("Invalid client ID.")
            return

        client = db.get(Client, client_id)

        if client is None or not client.is_active:
            print("Client not found or inactive.")
            return

        role = input("Role (admin/staff/reviewer): ").strip().lower()

        if role not in {"admin", "staff", "reviewer"}:
            print("Invalid role.")
            return

        password = getpass("Password (minimum 12 characters): ")
        confirm_password = getpass("Confirm password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            return

        try:
            password_hash = hash_password(password)
        except ValueError as exc:
            print(exc)
            return

        user = StaffUser(
            full_name=full_name,
            email=email,
            password_hash=password_hash,
            is_active=True,
        )

        db.add(user)
        db.flush()

        membership = ClientMembership(
            client_id=client.id,
            user_id=user.id,
            role=role,
        )

        db.add(membership)
        db.commit()

        print("\nStaff account created successfully.")
        print(f"User ID: {user.id}")
        print(f"Client: {client.name}")
        print(f"Role: {role}")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
