"""cameras and their photos with alerts (SRS section 3.10)

Revision ID: 0007
Revises: 0006
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GRANTS = """
DO $$ BEGIN
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'shf_app') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE ON cameras, camera_photos TO shf_app;
  END IF;
END $$
"""


def upgrade() -> None:
    time = sa.DateTime(timezone=True)
    op.create_table(
        "cameras",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("zone_id", sa.Uuid(), sa.ForeignKey("zones.id"), nullable=True),
        sa.Column("name_en", sa.String(80), nullable=True),
        sa.Column("name_km", sa.String(80), nullable=True),
        sa.Column("address", sa.String(300), nullable=False),
        sa.Column("address_small", sa.String(300), nullable=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_encrypted", sa.String(1000), nullable=True),
        sa.Column("alert_photos", sa.Boolean(), nullable=False),
        sa.Column("telegram_photos", sa.Boolean(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", time, nullable=True),
        sa.Column("removed_at", time, nullable=True),
        sa.Column("created_at", time, nullable=False),
        sa.CheckConstraint("coalesce(name_en, '') <> '' OR coalesce(name_km, '') <> ''", name="ck_cameras_name"),
    )
    op.create_index("ix_cameras_zone_id", "cameras", ["zone_id"])
    op.create_table(
        "camera_photos",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("camera_id", sa.Uuid(), sa.ForeignKey("cameras.id"), nullable=False),
        sa.Column("alert_id", sa.Uuid(), nullable=False),
        sa.Column("ts", time, nullable=False),
        sa.Column("file", sa.String(60), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
    )
    op.create_index("ix_camera_photos_alert_id", "camera_photos", ["alert_id"])
    op.create_index("ix_camera_photos_ts", "camera_photos", ["ts"])
    op.execute(GRANTS)


def downgrade() -> None:
    op.drop_table("camera_photos")
    op.drop_table("cameras")
