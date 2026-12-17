"""firmware

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

GRANTS = """
DO $$ BEGIN
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'shf_app') THEN
    GRANT SELECT, INSERT, UPDATE, DELETE ON firmware TO shf_app;
  END IF;
END $$
"""


def upgrade() -> None:
    op.create_table(
        "firmware",
        sa.Column("node_type", sa.String(30), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("node_type"),
    )
    op.execute(GRANTS)


def downgrade() -> None:
    op.drop_table("firmware")
