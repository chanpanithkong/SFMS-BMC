"""retire parts that belong to a removed node

Migration 0004 gave the top-up valve and the high-level switch to every hydroponic node, also to nodes that were
already removed. Such a part is marked removed at the time of its node, like the parts that the app removes itself.

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        UPDATE devices AS part SET removed_at = node.removed_at, is_enabled = false
        FROM devices AS node
        WHERE part.parent_id = node.id AND node.removed_at IS NOT NULL AND part.removed_at IS NULL
    """)


def downgrade() -> None:
    pass  # nothing to restore: the parts were never in use
