"""schedules

Revision ID: 0002
Revises: 0001
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GRANTS = """
DO $$ BEGIN
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'shf_app') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE ON schedules TO shf_app;
  END IF;
END $$
"""


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.create_table(
        "schedules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(10), nullable=False),
        sa.Column("params", json_type, nullable=False),
        sa.Column("days_of_week", json_type, nullable=False),
        sa.Column("time_local", sa.String(5), nullable=False),
        sa.Column("duration_sec", sa.Integer(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("action IN ('on','off','auto')", name="ck_schedules_action"),
        sa.CheckConstraint("duration_sec IS NULL OR duration_sec > 0", name="ck_schedules_duration"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_schedules_device_id"), "schedules", ["device_id"])
    op.execute(GRANTS)


def downgrade() -> None:
    op.drop_table("schedules")
