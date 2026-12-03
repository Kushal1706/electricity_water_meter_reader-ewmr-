import argparse
from getpass import getpass

from sqlalchemy import select

from mahe_metering.api.security import hash_password
from mahe_metering.db.models import Role, User, UserRole
from mahe_metering.db.session import SessionLocal


def create_admin(name: str, username: str, email: str) -> None:
    password = getpass("Initial admin password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords did not match")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters")

    with SessionLocal() as db:
        admin_role = db.scalar(select(Role).where(Role.name == "ADMIN"))
        if admin_role is None:
            raise SystemExit("ADMIN role is missing; run alembic upgrade head first")
        existing_admin = db.scalar(
            select(User.id).join(UserRole).where(UserRole.role_id == admin_role.id).limit(1)
        )
        if existing_admin is not None:
            raise SystemExit("An admin user already exists; create additional users through the admin API")
        user = User(
            name=name,
            username=username,
            email=email,
            password_hash=hash_password(password),
            user_roles=[UserRole(role=admin_role)],
        )
        db.add(user)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
        print(f"Created initial admin account: {username}")


def reset_admin_password(username: str | None = None) -> None:
    with SessionLocal() as db:
        administrators = list(
            db.scalars(
                select(User)
                .join(UserRole)
                .join(Role)
                .where(Role.name == "ADMIN")
                .order_by(User.username)
            ).unique().all()
        )
        if not administrators:
            raise SystemExit("No admin account exists; use create-admin to create the initial account")

        if username is None:
            print("Admin usernames:")
            for admin_user in administrators:
                print(f"- {admin_user.username}")
            if len(administrators) == 1:
                admin_user = administrators[0]
            else:
                selected_username = input("Username to reset: ").strip()
                admin_user = next(
                    (user for user in administrators if user.username == selected_username),
                    None,
                )
                if admin_user is None:
                    raise SystemExit("That username is not an admin account")
        else:
            admin_user = next(
                (user for user in administrators if user.username == username),
                None,
            )
            if admin_user is None:
                raise SystemExit("That username is not an admin account")

        password = getpass("New admin password (12+ characters): ")
        confirmation = getpass("Confirm new password: ")
        if password != confirmation:
            raise SystemExit("Passwords did not match")
        if len(password) < 12:
            raise SystemExit("Password must be at least 12 characters")

        admin_user.password_hash = hash_password(password)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise
        print(f"Password updated for admin account: {admin_user.username}")


def main() -> None:
    parser = argparse.ArgumentParser(description="MAHE metering project administration")
    subparsers = parser.add_subparsers(dest="command", required=True)
    admin = subparsers.add_parser("create-admin", help="Create the initial administrator account")
    admin.add_argument("--name", required=True)
    admin.add_argument("--username", required=True)
    admin.add_argument("--email", required=True)
    reset = subparsers.add_parser("reset-admin-password", help="Set a new password for an existing admin account")
    reset.add_argument("--username", help="Admin username; if omitted, usernames are listed for selection")
    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin(args.name, args.username, args.email)
    elif args.command == "reset-admin-password":
        reset_admin_password(args.username)


if __name__ == "__main__":
    main()
