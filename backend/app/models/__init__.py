"""Entities of SRS section 6.1."""
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.core.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


class UTCDateTime(TypeDecorator):
    """timestamptz that always returns aware UTC values, on SQLite too."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(timezone.utc) if value is not None else None

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


ONE_NAME = "coalesce(name_en, '') <> '' OR coalesce(name_km, '') <> ''"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin','user','viewer')", name="ck_users_role"),
        CheckConstraint("preferred_lang IN ('en','km')", name="ck_users_lang"),
    )
    id: Mapped[uuid.UUID] = pk()
    username: Mapped[str] = mapped_column(String(50), unique=True)
    display_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10))
    preferred_lang: Mapped[str] = mapped_column(String(2), default="en")
    telegram_chat_id: Mapped[Optional[str]] = mapped_column(String(32), unique=True)
    facebook_psid: Mapped[Optional[str]] = mapped_column(String(64), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=1)
    totp_secret: Mapped[Optional[str]] = mapped_column(String(64))  # FR-AUTH-10, admins only
    quiet_start: Mapped[Optional[str]] = mapped_column(String(5))  # "HH:MM" local time (FR-ALERT-15)
    quiet_end: Mapped[Optional[str]] = mapped_column(String(5))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Zone(Base):
    __tablename__ = "zones"
    __table_args__ = (
        CheckConstraint("type IN ('house','poultry','hydroponic','irrigation')", name="ck_zones_type"),
        CheckConstraint(ONE_NAME, name="ck_zones_name"),
    )
    id: Mapped[uuid.UUID] = pk()
    name_en: Mapped[Optional[str]] = mapped_column(String(80))
    name_km: Mapped[Optional[str]] = mapped_column(String(80))
    type: Mapped[str] = mapped_column(String(12))
    settings: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    removed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Device(Base):
    """A node (parent_id is null, has device_uid) or one of its sensors and actuators."""

    __tablename__ = "devices"
    __table_args__ = (
        CheckConstraint(ONE_NAME, name="ck_devices_name"),
        CheckConstraint("safety_class IN ('standard','high_power','dosing','circulation')", name="ck_devices_safety"),
    )
    id: Mapped[uuid.UUID] = pk()
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("devices.id"), index=True)
    device_uid: Mapped[Optional[str]] = mapped_column(String(40), unique=True)
    zone_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("zones.id"), index=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(80))
    name_km: Mapped[Optional[str]] = mapped_column(String(80))
    type: Mapped[str] = mapped_column(String(30))
    channel: Mapped[Optional[str]] = mapped_column(String(20))
    unit: Mapped[Optional[str]] = mapped_column(String(10))
    safety_class: Mapped[str] = mapped_column(String(12), default="standard")
    max_runtime_sec: Mapped[Optional[int]] = mapped_column(Integer)
    config: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    config_version: Mapped[int] = mapped_column(Integer, default=1)
    calibration: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    calibrated_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    removed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    metric: Mapped[str] = mapped_column(String(30), primary_key=True)
    ts: Mapped[datetime] = mapped_column(UTCDateTime, primary_key=True, index=True)
    value: Mapped[float] = mapped_column(Float)
    quality: Mapped[str] = mapped_column(String(8), default="good")


class SensorHourly(Base):
    __tablename__ = "sensor_hourly"
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id"), primary_key=True)
    metric: Mapped[str] = mapped_column(String(30), primary_key=True)
    ts: Mapped[datetime] = mapped_column(UTCDateTime, primary_key=True, index=True)
    min: Mapped[float] = mapped_column(Float)
    max: Mapped[float] = mapped_column(Float)
    avg: Mapped[float] = mapped_column(Float)
    count: Mapped[int] = mapped_column(Integer)


class AlertRule(Base):
    __tablename__ = "alert_rules"
    __table_args__ = (
        CheckConstraint("severity IN ('info','warning','critical')", name="ck_rules_severity"),
        CheckConstraint("cooldown_sec BETWEEN 60 AND 86400", name="ck_rules_cooldown"),
        CheckConstraint("hold_sec >= 0", name="ck_rules_hold"),
    )
    id: Mapped[uuid.UUID] = pk()
    code: Mapped[Optional[str]] = mapped_column(String(40), unique=True)  # built-in rules only
    name_en: Mapped[Optional[str]] = mapped_column(String(120))
    name_km: Mapped[Optional[str]] = mapped_column(String(120))
    device_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("devices.id"))
    zone_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("zones.id"))
    metric: Mapped[str] = mapped_column(String(30))
    operator: Mapped[Optional[str]] = mapped_column(String(2))
    threshold: Mapped[Optional[float]] = mapped_column(Float)
    clear_margin: Mapped[float] = mapped_column(Float, default=0.0)
    hold_sec: Mapped[int] = mapped_column(Integer, default=0)
    severity: Mapped[str] = mapped_column(String(8))
    cooldown_sec: Mapped[int] = mapped_column(Integer, default=1800)
    recipients: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Camera(Base):
    """An IP camera (SRS section 3.10). After its removal only the names stay, for the photos of earlier alerts."""

    __tablename__ = "cameras"
    __table_args__ = (CheckConstraint(ONE_NAME, name="ck_cameras_name"),)
    id: Mapped[uuid.UUID] = pk()
    zone_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("zones.id"), index=True)
    name_en: Mapped[Optional[str]] = mapped_column(String(80))
    name_km: Mapped[Optional[str]] = mapped_column(String(80))
    address: Mapped[str] = mapped_column(String(300))
    address_small: Mapped[Optional[str]] = mapped_column(String(300))
    username: Mapped[str] = mapped_column(String(64), default="")
    password_encrypted: Mapped[Optional[str]] = mapped_column(String(1000))
    alert_photos: Mapped[bool] = mapped_column(Boolean, default=True)
    telegram_photos: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    removed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class CameraPhoto(Base):
    """A photo taken when an alert started. The picture is a file in PHOTO_DIR."""

    __tablename__ = "camera_photos"
    id: Mapped[uuid.UUID] = pk()
    camera_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cameras.id"))
    alert_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)  # the alert.raised row in event_logs
    ts: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    file: Mapped[str] = mapped_column(String(60))
    size: Mapped[int] = mapped_column(Integer)


class Schedule(Base):
    """A timed action on one output. Times are Phnom Penh time; days are 1 = Monday to 7 = Sunday."""

    __tablename__ = "schedules"
    __table_args__ = (
        CheckConstraint("action IN ('on','off','auto')", name="ck_schedules_action"),
        CheckConstraint("duration_sec IS NULL OR duration_sec > 0", name="ck_schedules_duration"),
    )
    id: Mapped[uuid.UUID] = pk()
    device_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("devices.id"), index=True)
    action: Mapped[str] = mapped_column(String(10))
    params: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    days_of_week: Mapped[List[int]] = mapped_column(JSONType)
    time_local: Mapped[str] = mapped_column(String(5))
    duration_sec: Mapped[Optional[int]] = mapped_column(Integer)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)  # times before the last change never run


class Firmware(Base):
    """The last uploaded firmware for each type of node (FR-ADMIN-13)."""

    __tablename__ = "firmware"
    node_type: Mapped[str] = mapped_column(String(30), primary_key=True)
    version: Mapped[str] = mapped_column(String(20))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    uploaded_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class EventLog(Base):
    """Append-only. Recovery and acknowledgement are new rows that point to the alert through ref_id."""

    __tablename__ = "event_logs"
    __table_args__ = (Index("ix_event_logs_type_ts", "event_type", "ts"), Index("ix_event_logs_zone_ts", "zone_id", "ts"))
    id: Mapped[uuid.UUID] = pk()
    ts: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[Optional[str]] = mapped_column(String(8))
    actor_type: Mapped[str] = mapped_column(String(10), default="system")
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    source_ip: Mapped[Optional[str]] = mapped_column(String(64))
    device_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("devices.id"), index=True)
    zone_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("zones.id"))
    result: Mapped[Optional[str]] = mapped_column(String(40))
    details: Mapped[Dict[str, Any]] = mapped_column(JSONType, default=dict)
    ref_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid, index=True)
    source_event_id: Mapped[Optional[str]] = mapped_column(String(80), unique=True)
