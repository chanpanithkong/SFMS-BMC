"""irrigation zones (SRS section 3.9)

Revision ID: 0005
Revises: 0004
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_zones_type", "zones", type_="check")
    op.create_check_constraint("ck_zones_type", "zones", "type IN ('house','poultry','hydroponic','irrigation')")


def downgrade() -> None:
    op.drop_constraint("ck_zones_type", "zones", type_="check")
    op.create_check_constraint("ck_zones_type", "zones", "type IN ('house','poultry','hydroponic')")
