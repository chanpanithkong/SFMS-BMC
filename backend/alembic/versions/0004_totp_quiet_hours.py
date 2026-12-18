"""two-factor sign-in, quiet hours and the top-up valve parts

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


JSON = sa.JSON().with_variant(JSONB(), "postgresql")
PARTS = (("topup_valve", "Top-up valve", "វ៉ាល់បំពេញទឹក", "gpio21"), ("high_level", "High-level switch", "កុងតាក់កម្រិតទឹកខ្ពស់", "gpio22"))


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_secret", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("quiet_start", sa.String(5), nullable=True))
    op.add_column("users", sa.Column("quiet_end", sa.String(5), nullable=True))
    # Each hydroponic node gets the top-up valve and the high-level switch, disabled until they are fitted (FR-HYDRO-11)
    devices = sa.table("devices", sa.column("id", sa.Uuid()), sa.column("parent_id", sa.Uuid()), sa.column("zone_id", sa.Uuid()),
                       sa.column("name_en", sa.String()), sa.column("name_km", sa.String()), sa.column("type", sa.String()),
                       sa.column("channel", sa.String()), sa.column("safety_class", sa.String()), sa.column("config", JSON),
                       sa.column("calibration", JSON), sa.column("config_version", sa.Integer()), sa.column("is_enabled", sa.Boolean()),
                       sa.column("created_at", sa.DateTime(timezone=True)), sa.column("device_uid", sa.String()), sa.column("removed_at", sa.DateTime(timezone=True)))
    bind = op.get_bind()
    nodes = bind.execute(sa.select(devices.c.id, devices.c.zone_id).where(devices.c.type == "hydroponic_node", devices.c.parent_id.is_(None),
                                                                    devices.c.removed_at.is_(None))).all()  # removed nodes keep their history only
    for node_id, zone_id in nodes:
        have = set(bind.scalars(sa.select(devices.c.type).where(devices.c.parent_id == node_id)))
        for kind, en, km, channel in PARTS:
            if kind not in have:
                bind.execute(devices.insert().values(id=uuid.uuid4(), parent_id=node_id, zone_id=zone_id, name_en=en, name_km=km, type=kind, channel=channel,
                                                     safety_class="standard", config={}, calibration={}, config_version=1, is_enabled=False,
                                                     created_at=datetime.now(timezone.utc)))


def downgrade() -> None:
    op.execute("DELETE FROM devices WHERE type IN ('topup_valve', 'high_level') AND is_enabled = false")
    for name in ("quiet_end", "quiet_start", "totp_secret"):
        op.drop_column("users", name)
