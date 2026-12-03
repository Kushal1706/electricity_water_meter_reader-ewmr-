"""Store raw Cloud Vision responses with meter readings.

Revision ID: 0003_store_ocr_response
Revises: 0002_seed_application_roles
Create Date: 2026-10-26
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_store_ocr_response"
down_revision = "0002_seed_application_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "meter_readings",
        sa.Column("ocr_response", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("meter_readings", "ocr_response")
