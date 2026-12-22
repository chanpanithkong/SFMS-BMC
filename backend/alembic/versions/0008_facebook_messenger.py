"""Facebook Messenger account linking (PSID) on users

Revision ID: 0008
Revises: 0007
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("facebook_psid", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_users_facebook_psid", "users", ["facebook_psid"])


def downgrade() -> None:
    op.drop_constraint("uq_users_facebook_psid", "users", type_="unique")
    op.drop_column("users", "facebook_psid")
