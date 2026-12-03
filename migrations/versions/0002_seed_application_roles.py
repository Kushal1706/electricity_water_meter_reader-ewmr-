"""Seed API access roles.

Revision ID: 0002_seed_application_roles
Revises: 0001_initial_schema
Create Date: 2026-10-26
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_seed_application_roles"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    roles = sa.table(
        "roles",
        sa.column("name", sa.String(length=50)),
        sa.column("description", sa.String(length=255)),
    )
    op.bulk_insert(
        roles,
        [
            {"name": "ADMIN", "description": "Manage users and campus utility data"},
            {"name": "OPERATOR", "description": "Record and import meter readings"},
            {"name": "READER", "description": "Read campus utility data"},
        ],
    )


def downgrade() -> None:
    op.execute("DELETE FROM roles WHERE name IN ('ADMIN', 'OPERATOR', 'READER')")
