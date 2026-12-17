"""phase 1

Revision ID: 0001
Revises: 
Create Date: 2026-12-17 10:26:12.117313
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Weekly partitions: creates the next 5 weeks and drops those older than 90 days (section 6.3).
# It runs with the owner's rights, so the retention role needs no other way to change tables.
PARTITIONS = """
CREATE FUNCTION shf_maintain_partitions() RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  week date;
  part record;
BEGIN
  FOR i IN -1..5 LOOP
    week := date_trunc('week', now() AT TIME ZONE 'UTC')::date + i * 7;
    EXECUTE format('CREATE TABLE IF NOT EXISTS %I PARTITION OF sensor_readings FOR VALUES FROM (%L) TO (%L)',
                   'sensor_readings_' || to_char(week, 'YYYYMMDD'), week || ' 00:00+00', week + 7 || ' 00:00+00');
  END LOOP;
  FOR part IN SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
              WHERE i.inhparent = 'sensor_readings'::regclass LOOP
    IF to_date(right(part.relname, 8), 'YYYYMMDD') + 7 <= (now() - interval '90 days')::date THEN
      EXECUTE format('DROP TABLE %I', part.relname);
    END IF;
  END LOOP;
END $$
"""

# The application can add to event_logs but never change or remove an entry (NFR-SEC-12)
GRANTS = """
DO $$ BEGIN
  REVOKE ALL ON FUNCTION shf_maintain_partitions() FROM PUBLIC;
  IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'shf_app') THEN
    GRANT USAGE ON SCHEMA public TO shf_app, shf_retention;
    GRANT SELECT, INSERT, UPDATE, DELETE ON users, zones, devices, alert_rules, sensor_hourly TO shf_app;
    GRANT SELECT, INSERT ON event_logs, sensor_readings TO shf_app;
    GRANT SELECT, DELETE ON event_logs, sensor_hourly TO shf_retention;
    GRANT EXECUTE ON FUNCTION shf_maintain_partitions() TO shf_retention;
  END IF;
END $$
"""


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('display_name', sa.String(length=120), nullable=False),
    sa.Column('password_hash', sa.String(length=200), nullable=False),
    sa.Column('role', sa.String(length=10), nullable=False),
    sa.Column('preferred_lang', sa.String(length=2), nullable=False),
    sa.Column('telegram_chat_id', sa.String(length=32), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('must_change_password', sa.Boolean(), nullable=False),
    sa.Column('token_version', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("preferred_lang IN ('en','km')", name='ck_users_lang'),
    sa.CheckConstraint("role IN ('admin','user','viewer')", name='ck_users_role'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('telegram_chat_id'),
    sa.UniqueConstraint('username')
    )
    op.create_table('zones',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('name_en', sa.String(length=80), nullable=True),
    sa.Column('name_km', sa.String(length=80), nullable=True),
    sa.Column('type', sa.String(length=12), nullable=False),
    sa.Column('settings', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("coalesce(name_en, '') <> '' OR coalesce(name_km, '') <> ''", name='ck_zones_name'),
    sa.CheckConstraint("type IN ('house','poultry','hydroponic')", name='ck_zones_type'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('devices',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('parent_id', sa.Uuid(), nullable=True),
    sa.Column('device_uid', sa.String(length=40), nullable=True),
    sa.Column('zone_id', sa.Uuid(), nullable=False),
    sa.Column('name_en', sa.String(length=80), nullable=True),
    sa.Column('name_km', sa.String(length=80), nullable=True),
    sa.Column('type', sa.String(length=30), nullable=False),
    sa.Column('channel', sa.String(length=20), nullable=True),
    sa.Column('unit', sa.String(length=10), nullable=True),
    sa.Column('safety_class', sa.String(length=12), nullable=False),
    sa.Column('max_runtime_sec', sa.Integer(), nullable=True),
    sa.Column('config', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('config_version', sa.Integer(), nullable=False),
    sa.Column('calibration', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('calibrated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_enabled', sa.Boolean(), nullable=False),
    sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("coalesce(name_en, '') <> '' OR coalesce(name_km, '') <> ''", name='ck_devices_name'),
    sa.CheckConstraint("safety_class IN ('standard','high_power','dosing','circulation')", name='ck_devices_safety'),
    sa.ForeignKeyConstraint(['parent_id'], ['devices.id'], ),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('device_uid')
    )
    op.create_index(op.f('ix_devices_parent_id'), 'devices', ['parent_id'], unique=False)
    op.create_index(op.f('ix_devices_zone_id'), 'devices', ['zone_id'], unique=False)
    op.create_table('alert_rules',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('code', sa.String(length=40), nullable=True),
    sa.Column('name_en', sa.String(length=120), nullable=True),
    sa.Column('name_km', sa.String(length=120), nullable=True),
    sa.Column('device_id', sa.Uuid(), nullable=True),
    sa.Column('zone_id', sa.Uuid(), nullable=True),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('operator', sa.String(length=2), nullable=True),
    sa.Column('threshold', sa.Float(), nullable=True),
    sa.Column('clear_margin', sa.Float(), nullable=False),
    sa.Column('hold_sec', sa.Integer(), nullable=False),
    sa.Column('severity', sa.String(length=8), nullable=False),
    sa.Column('cooldown_sec', sa.Integer(), nullable=False),
    sa.Column('recipients', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('is_builtin', sa.Boolean(), nullable=False),
    sa.Column('is_enabled', sa.Boolean(), nullable=False),
    sa.CheckConstraint("severity IN ('info','warning','critical')", name='ck_rules_severity'),
    sa.CheckConstraint('cooldown_sec BETWEEN 60 AND 86400', name='ck_rules_cooldown'),
    sa.CheckConstraint('hold_sec >= 0', name='ck_rules_hold'),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_table('event_logs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), nullable=False),
    sa.Column('event_type', sa.String(length=40), nullable=False),
    sa.Column('severity', sa.String(length=8), nullable=True),
    sa.Column('actor_type', sa.String(length=10), nullable=False),
    sa.Column('actor_id', sa.Uuid(), nullable=True),
    sa.Column('source_ip', sa.String(length=64), nullable=True),
    sa.Column('device_id', sa.Uuid(), nullable=True),
    sa.Column('zone_id', sa.Uuid(), nullable=True),
    sa.Column('result', sa.String(length=40), nullable=True),
    sa.Column('details', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('ref_id', sa.Uuid(), nullable=True),
    sa.Column('source_event_id', sa.String(length=80), nullable=True),
    sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source_event_id')
    )
    op.create_index(op.f('ix_event_logs_device_id'), 'event_logs', ['device_id'], unique=False)
    op.create_index(op.f('ix_event_logs_ref_id'), 'event_logs', ['ref_id'], unique=False)
    op.create_index(op.f('ix_event_logs_ts'), 'event_logs', ['ts'], unique=False)
    op.create_index('ix_event_logs_type_ts', 'event_logs', ['event_type', 'ts'], unique=False)
    op.create_index('ix_event_logs_zone_ts', 'event_logs', ['zone_id', 'ts'], unique=False)
    op.create_table('sensor_hourly',
    sa.Column('device_id', sa.Uuid(), nullable=False),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), nullable=False),
    sa.Column('min', sa.Float(), nullable=False),
    sa.Column('max', sa.Float(), nullable=False),
    sa.Column('avg', sa.Float(), nullable=False),
    sa.Column('count', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.PrimaryKeyConstraint('device_id', 'metric', 'ts')
    )
    op.create_index(op.f('ix_sensor_hourly_ts'), 'sensor_hourly', ['ts'], unique=False)
    op.create_table('sensor_readings',
    sa.Column('device_id', sa.Uuid(), nullable=False),
    sa.Column('metric', sa.String(length=30), nullable=False),
    sa.Column('ts', sa.DateTime(timezone=True), nullable=False),
    sa.Column('value', sa.Float(), nullable=False),
    sa.Column('quality', sa.String(length=8), nullable=False),
    sa.ForeignKeyConstraint(['device_id'], ['devices.id'], ),
    sa.PrimaryKeyConstraint('device_id', 'metric', 'ts'),
    postgresql_partition_by='RANGE (ts)'
    )
    op.create_index(op.f('ix_sensor_readings_ts'), 'sensor_readings', ['ts'], unique=False)
    op.execute(PARTITIONS)
    op.execute('SELECT shf_maintain_partitions()')
    op.execute(GRANTS)


def downgrade() -> None:
    op.drop_index(op.f('ix_sensor_readings_ts'), table_name='sensor_readings')
    op.drop_table('sensor_readings')
    op.drop_index(op.f('ix_sensor_hourly_ts'), table_name='sensor_hourly')
    op.drop_table('sensor_hourly')
    op.drop_index('ix_event_logs_zone_ts', table_name='event_logs')
    op.drop_index('ix_event_logs_type_ts', table_name='event_logs')
    op.drop_index(op.f('ix_event_logs_ts'), table_name='event_logs')
    op.drop_index(op.f('ix_event_logs_ref_id'), table_name='event_logs')
    op.drop_index(op.f('ix_event_logs_device_id'), table_name='event_logs')
    op.drop_table('event_logs')
    op.drop_table('alert_rules')
    op.drop_index(op.f('ix_devices_zone_id'), table_name='devices')
    op.drop_index(op.f('ix_devices_parent_id'), table_name='devices')
    op.drop_table('devices')
    op.drop_table('zones')
    op.drop_table('users')
    op.execute('DROP FUNCTION shf_maintain_partitions()')
