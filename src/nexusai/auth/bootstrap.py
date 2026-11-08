"""CLI bootstrap script to provision or update an administrator account."""

from __future__ import annotations

import argparse
import sys

from nexusai.config import get_settings
from nexusai.db.repository import get_repository


def bootstrap_admin(email: str, password: str, name: str = "System Administrator") -> None:
    """Provision or update administrator account securely."""
    if not email or not password:
        print("Error: Both --email and --password are required to bootstrap an administrator account.", file=sys.stderr)
        sys.exit(1)

    repo = get_repository()
    admin = repo.ensure_admin_user(email=email, password=password, name=name)
    print("Administrator successfully provisioned:")
    print(f"  ID:    {admin['id']}")
    print(f"  Email: {admin['email']}")
    print(f"  Name:  {admin['name']}")
    print(f"  Role:  {admin['role']}")


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="NexusAI Administrator Account Bootstrap")
    parser.add_argument("--email", default=settings.admin_email, help="Administrator email address")
    parser.add_argument("--password", default=settings.admin_password, help="Administrator plaintext password")
    parser.add_argument("--name", default=settings.admin_name, help="Administrator display name")

    args = parser.parse_args()

    if not args.email or not args.password:
        print(
            "Usage: python -m nexusai.auth.bootstrap --email <admin_email> --password <admin_password> [--name <name>]"
        )
        print("Or set ADMIN_EMAIL and ADMIN_PASSWORD in your environment (.env).")
        sys.exit(1)

    bootstrap_admin(email=args.email, password=args.password, name=args.name)


if __name__ == "__main__":
    main()
