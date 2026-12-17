from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, index=True)  # Admin, Maintenance Manager, Technician
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    assigned_work_orders = relationship(
        "WorkOrder",
        foreign_keys="WorkOrder.assigned_to_id",
        back_populates="assigned_to",
    )
    created_work_orders = relationship(
        "WorkOrder",
        foreign_keys="WorkOrder.created_by_id",
        back_populates="created_by",
    )


class Building(Base):
    __tablename__ = "buildings"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(40), unique=True, index=True, nullable=False)
    name = Column(String(150), nullable=False)
    address = Column(String(255), nullable=True)
    floors = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    assets = relationship("Asset", back_populates="building")


class Asset(Base):
    __tablename__ = "assets"

    asset_id = Column(String(64), primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    asset_type = Column(String(64), nullable=False, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="RESTRICT"), nullable=False, index=True)
    location = Column(String(150), nullable=False)
    manufacturer = Column(String(120), nullable=False)
    model = Column(String(120), nullable=False)
    installation_date = Column(Date, nullable=False)
    operational_status = Column(String(50), default="Operational", nullable=False, index=True)
    last_maintenance_date = Column(Date, nullable=True)

    current_health_score = Column(Float, nullable=True)
    previous_health_score = Column(Float, nullable=True)
    health_band = Column(String(32), nullable=True, index=True)  # Good, Watch, Critical, Insufficient Data
    health_trend = Column(String(32), nullable=True)  # Improving, Stable, Declining, Unknown

    is_archived = Column(Boolean, default=False, nullable=False, index=True)
    archived_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    building = relationship("Building", back_populates="assets")
    sensor_readings = relationship("SensorReading", back_populates="asset", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="asset", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="asset", cascade="all, delete-orphan")
    work_orders = relationship("WorkOrder", back_populates="asset", cascade="all, delete-orphan")
    maintenance_records = relationship("MaintenanceRecord", back_populates="asset", cascade="all, delete-orphan")
    thresholds = relationship("AssetThreshold", back_populates="asset", cascade="all, delete-orphan")


class AssetThreshold(Base):
    __tablename__ = "asset_thresholds"
    __table_args__ = (
        UniqueConstraint("asset_type", "asset_id", "parameter", name="uq_threshold_scope_param"),
    )

    id = Column(Integer, primary_key=True, index=True)
    asset_type = Column(String(64), nullable=False, index=True)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=True, index=True)
    parameter = Column(String(50), nullable=False)  # temperature, vibration, pressure, power_draw, runtime_hours
    unit = Column(String(32), nullable=False)

    normal_min = Column(Float, nullable=False)
    normal_max = Column(Float, nullable=False)
    warning_min = Column(Float, nullable=True)
    warning_max = Column(Float, nullable=False)
    critical_min = Column(Float, nullable=True)
    critical_max = Column(Float, nullable=False)

    # Physical/impossible limits for preprocessing quarantine
    valid_min = Column(Float, nullable=False)
    valid_max = Column(Float, nullable=False)

    weight = Column(Float, default=0.25, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    asset = relationship("Asset", back_populates="thresholds")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint("asset_id", "timestamp", name="uq_asset_timestamp"),
        Index("ix_sensor_asset_ts", "asset_id", "timestamp"),
    )

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False, index=True)
    temperature = Column(Float, nullable=False)
    vibration = Column(Float, nullable=False)
    pressure = Column(Float, nullable=False)
    power_draw = Column(Float, nullable=False)
    runtime_hours = Column(Float, nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)

    quality_status = Column(String(32), default="valid", nullable=False)  # valid, abnormal
    abnormal_flags = Column(Text, default="[]", nullable=False)  # JSON list
    source = Column(String(32), default="api", nullable=False)
    ingested_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    asset = relationship("Asset", back_populates="sensor_readings")


class QuarantinedReading(Base):
    __tablename__ = "quarantined_readings"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(64), nullable=True, index=True)
    timestamp_raw = Column(String(100), nullable=True)
    raw_payload = Column(Text, nullable=False)
    validation_reason = Column(String(500), nullable=False)
    source = Column(String(32), default="api", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_prediction_asset_ts", "asset_id", "prediction_timestamp"),
    )

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False, index=True)
    prediction_timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    latest_reading_timestamp = Column(DateTime(timezone=True), nullable=True)

    failure_probability = Column(Float, nullable=True)
    prediction_horizon_hours = Column(Integer, nullable=False, default=24)
    model_version = Column(String(64), nullable=False)
    prediction_result = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="ok")  # ok, insufficient_data, stale_data
    status_message = Column(String(500), nullable=True)
    is_probability_estimate = Column(Boolean, default=True, nullable=False)

    rul_hours = Column(Float, nullable=True)
    rul_lower_hours = Column(Float, nullable=True)
    rul_upper_hours = Column(Float, nullable=True)
    rul_method = Column(String(120), nullable=True)
    rul_uncertainty_note = Column(String(500), nullable=True)

    health_score = Column(Float, nullable=True)
    health_band = Column(String(32), nullable=True)
    explanation_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    asset = relationship("Asset", back_populates="predictions")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alert_asset_issue_status", "asset_id", "issue_key", "status"),
    )

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False, index=True)
    alert_category = Column(String(64), nullable=False, index=True)
    issue_key = Column(String(100), nullable=False, index=True)
    severity = Column(String(32), nullable=False, index=True)  # Critical, High, Medium, Low
    description = Column(Text, nullable=False)

    first_detected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    latest_detected_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    occurrence_count = Column(Integer, default=1, nullable=False)

    status = Column(String(32), default="Open", nullable=False, index=True)  # Open, Acknowledged, Resolved, Reopened
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolved_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id", ondelete="SET NULL"), nullable=True)

    asset = relationship("Asset", back_populates="alerts")
    work_order = relationship("WorkOrder", foreign_keys=[work_order_id])


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id = Column(Integer, primary_key=True, index=True)
    work_order_code = Column(String(40), unique=True, index=True, nullable=False)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False, index=True)
    alert_id = Column(Integer, nullable=True, index=True)

    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    priority = Column(String(32), default="Medium", nullable=False, index=True)  # Critical, High, Medium, Low
    status = Column(String(32), default="Open", nullable=False, index=True)  # Open, Assigned, In Progress, Completed, Cancelled

    assigned_to_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    inspection_notes = Column(Text, nullable=True)
    repair_actions = Column(Text, nullable=True)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    asset = relationship("Asset", back_populates="work_orders")
    assigned_to = relationship("User", foreign_keys=[assigned_to_id], back_populates="assigned_work_orders")
    created_by = relationship("User", foreign_keys=[created_by_id], back_populates="created_work_orders")
    maintenance_records = relationship("MaintenanceRecord", back_populates="work_order")


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(Integer, primary_key=True, index=True)
    asset_id = Column(String(64), ForeignKey("assets.asset_id", ondelete="CASCADE"), nullable=False, index=True)
    work_order_id = Column(Integer, ForeignKey("work_orders.id", ondelete="SET NULL"), nullable=True, index=True)
    performed_by_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)

    maintenance_type = Column(String(50), default="Corrective", nullable=False)
    summary = Column(String(255), nullable=False)
    inspection_notes = Column(Text, nullable=True)
    repair_actions = Column(Text, nullable=True)
    performed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    asset = relationship("Asset", back_populates="maintenance_records")
    work_order = relationship("WorkOrder", back_populates="maintenance_records")
    performed_by = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    entity_id = Column(String(64), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True)
    value = Column(String(255), nullable=False)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
