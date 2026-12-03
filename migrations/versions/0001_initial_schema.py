"""Create the initial MAHE utilities metering schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-10-26
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
        sa.UniqueConstraint("name", name="uq_roles_name"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("username", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("username", name="uq_users_username"),
    )
    op.create_table(
        "sites",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_sites"),
        sa.UniqueConstraint("code", name="uq_sites_code"),
    )
    op.create_table(
        "meter_types",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_meter_types"),
        sa.UniqueConstraint("name", name="uq_meter_types_name"),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("role_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name="fk_user_roles_role_id_roles", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_user_roles_user_id_users", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("user_id", "role_id", name="pk_user_roles"),
    )
    op.create_table(
        "meters",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("site_id", sa.BigInteger(), nullable=False),
        sa.Column("meter_type_id", sa.BigInteger(), nullable=False),
        sa.Column("meter_number", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["meter_type_id"], ["meter_types.id"], name="fk_meters_meter_type_id_meter_types", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["site_id"], ["sites.id"], name="fk_meters_site_id_sites", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_meters"),
        sa.UniqueConstraint("site_id", "meter_number", name="uq_meters_site_meter_number"),
    )
    op.create_index("ix_meters_site_id", "meters", ["site_id"])
    op.create_index("ix_meters_meter_type_id", "meters", ["meter_type_id"])
    op.create_table(
        "meter_readings",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("meter_id", sa.BigInteger(), nullable=False),
        sa.Column("captured_by", sa.BigInteger(), nullable=False),
        sa.Column("reading_value", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("reading_unit", sa.String(length=30), nullable=False),
        sa.Column("reading_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ocr_value", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("ocr_confidence", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["captured_by"], ["users.id"], name="fk_meter_readings_captured_by_users", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["meter_id"], ["meters.id"], name="fk_meter_readings_meter_id_meters", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id", name="pk_meter_readings"),
    )
    op.create_index("ix_meter_readings_meter_id", "meter_readings", ["meter_id"])
    op.create_index("ix_meter_readings_captured_by", "meter_readings", ["captured_by"])
    op.create_index("ix_meter_readings_meter_timestamp", "meter_readings", ["meter_id", "reading_timestamp"])

    op.execute(
        "CREATE FUNCTION set_updated_at() RETURNS trigger "
        "LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at = CURRENT_TIMESTAMP; RETURN NEW; END $$"
    )
    for table_name in ("users", "sites", "meters", "meter_readings"):
        op.execute(
            f"CREATE TRIGGER trg_{table_name}_updated_at BEFORE UPDATE ON {table_name} "
            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )

    meter_types = sa.table(
        "meter_types",
        sa.column("name", sa.String(length=50)),
        sa.column("description", sa.String(length=255)),
    )
    op.bulk_insert(
        meter_types,
        [
            {"name": "ELECTRICITY", "description": "Electricity meter"},
            {"name": "WATER", "description": "Water meter"},
        ],
    )


def downgrade() -> None:
    op.drop_index("ix_meter_readings_meter_timestamp", table_name="meter_readings")
    op.drop_index("ix_meter_readings_captured_by", table_name="meter_readings")
    op.drop_index("ix_meter_readings_meter_id", table_name="meter_readings")
    op.drop_table("meter_readings")
    op.drop_index("ix_meters_meter_type_id", table_name="meters")
    op.drop_index("ix_meters_site_id", table_name="meters")
    op.drop_table("meters")
    op.drop_table("meter_types")
    op.drop_table("user_roles")
    op.drop_table("sites")
    op.drop_table("users")
    op.drop_table("roles")
    op.execute("DROP FUNCTION set_updated_at()")
