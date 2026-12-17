from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


AssetTypeLiteral = Literal[
    "Chiller",
    "Water Pump",
    "Generator",
    "Air Handling Unit",
    "Elevator",
]

OperationalStatusLiteral = Literal[
    "Operational",
    "Degraded",
    "Under Maintenance",
    "Out of Service",
    "Archived",
]

RoleLiteral = Literal["Admin", "Maintenance Manager", "Technician"]
PriorityLiteral = Literal["Critical", "High", "Medium", "Low"]
WorkOrderStatusLiteral = Literal["Open", "Assigned", "In Progress", "Completed", "Cancelled"]
AlertStatusLiteral = Literal["Open", "Acknowledged", "Resolved", "Reopened"]


# --- Auth & Users ---
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleLiteral = "Technician"


class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    role: RoleLiteral = "Technician"


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    role: Optional[RoleLiteral] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Buildings ---
class BuildingCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=150)
    address: Optional[str] = Field(None, max_length=255)
    floors: int = Field(1, ge=1, le=200)


class BuildingUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    address: Optional[str] = Field(None, max_length=255)
    floors: Optional[int] = Field(None, ge=1, le=200)


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    address: Optional[str] = None
    floors: int
    created_at: datetime


# --- Assets ---
class AssetCreate(BaseModel):
    asset_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=150)
    asset_type: AssetTypeLiteral
    building_id: int
    location: str = Field(..., min_length=2, max_length=150)
    manufacturer: str = Field(..., min_length=2, max_length=120)
    model: str = Field(..., min_length=1, max_length=120)
    installation_date: date
    operational_status: OperationalStatusLiteral = "Operational"
    last_maintenance_date: Optional[date] = None


class AssetUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    asset_type: Optional[AssetTypeLiteral] = None
    building_id: Optional[int] = None
    location: Optional[str] = Field(None, min_length=2, max_length=150)
    manufacturer: Optional[str] = Field(None, min_length=2, max_length=120)
    model: Optional[str] = Field(None, min_length=1, max_length=120)
    installation_date: Optional[date] = None
    operational_status: Optional[OperationalStatusLiteral] = None
    last_maintenance_date: Optional[date] = None


class AssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    asset_id: str
    name: str
    asset_type: str
    building_id: int
    building_name: Optional[str] = None
    location: str
    manufacturer: str
    model: str
    installation_date: date
    operational_status: str
    last_maintenance_date: Optional[date] = None
    current_health_score: Optional[float] = None
    previous_health_score: Optional[float] = None
    health_band: Optional[str] = None
    health_trend: Optional[str] = None
    is_archived: bool
    archived_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


# --- Sensors ---
class SensorReadingIn(BaseModel):
    asset_id: str = Field(..., min_length=1, max_length=64)
    temperature: float
    vibration: float
    pressure: float
    power_draw: float
    runtime_hours: float
    timestamp: str  # Validated in preprocessing for strict UTC ISO-8601 & error reporting


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: str
    temperature: float
    vibration: float
    pressure: float
    power_draw: float
    runtime_hours: float
    timestamp: datetime
    quality_status: str
    abnormal_flags: list[str] = []
    source: str
    ingested_at: datetime


class QuarantinedReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: Optional[str] = None
    timestamp_raw: Optional[str] = None
    raw_payload: str
    validation_reason: str
    source: str
    created_at: datetime


class SensorIngestResponse(BaseModel):
    status: str
    reading: Optional[SensorReadingOut] = None
    quarantined_id: Optional[int] = None
    validation_reason: Optional[str] = None
    health_score: Optional[float] = None
    health_band: Optional[str] = None
    prediction_summary: Optional[dict[str, Any]] = None
    alerts_triggered: list[dict[str, Any]] = []


class CsvRowError(BaseModel):
    row_number: int
    asset_id: Optional[str] = None
    reason: str
    raw_row: dict[str, Any]


class CsvUploadReport(BaseModel):
    total_rows: int
    accepted_count: int
    rejected_count: int
    duplicate_count: int
    accepted_asset_ids: list[str]
    rejected_records: list[CsvRowError]


# --- Thresholds & Settings ---
class AssetThresholdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_type: str
    asset_id: Optional[str] = None
    parameter: str
    unit: str
    normal_min: float
    normal_max: float
    warning_min: Optional[float] = None
    warning_max: float
    critical_min: Optional[float] = None
    critical_max: float
    valid_min: float
    valid_max: float
    weight: float
    updated_at: datetime


class AssetThresholdUpdate(BaseModel):
    normal_min: Optional[float] = None
    normal_max: Optional[float] = None
    warning_min: Optional[float] = None
    warning_max: Optional[float] = None
    critical_min: Optional[float] = None
    critical_max: Optional[float] = None
    valid_min: Optional[float] = None
    valid_max: Optional[float] = None
    weight: Optional[float] = Field(None, ge=0.0, le=1.0)


class SystemSettingsUpdate(BaseModel):
    stale_interval_minutes: Optional[int] = Field(None, ge=5, le=10080)
    prediction_horizon_hours: Optional[int] = Field(None, ge=1, le=720)
    health_good_min: Optional[float] = Field(None, ge=50, le=99)
    health_watch_min: Optional[float] = Field(None, ge=10, le=80)
    high_risk_threshold: Optional[float] = Field(None, ge=0.1, le=0.95)


# --- Predictions & Explanations & LLM ---
class FeatureContribution(BaseModel):
    feature: str
    display_name: str
    current_value: Any
    normal_range: str
    contribution: float
    direction: Literal["increases_risk", "decreases_risk", "neutral"]


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: str
    prediction_timestamp: datetime
    latest_reading_timestamp: Optional[datetime] = None
    failure_probability: Optional[float] = None
    prediction_horizon_hours: int
    model_version: str
    prediction_result: str
    status: str
    status_message: Optional[str] = None
    is_probability_estimate: bool
    rul_hours: Optional[float] = None
    rul_lower_hours: Optional[float] = None
    rul_upper_hours: Optional[float] = None
    rul_method: Optional[str] = None
    rul_uncertainty_note: Optional[str] = None
    health_score: Optional[float] = None
    health_band: Optional[str] = None
    explanation: dict[str, Any] = {}


class LlmRecommendationOut(BaseModel):
    asset_id: str
    source: str  # "gemini" or "deterministic_fallback"
    is_fallback: bool
    generated_at: datetime
    summary_of_condition: str
    contributing_abnormal_readings: list[str]
    recommended_inspection_steps: list[str]
    suggested_maintenance_priority: str
    suggested_next_action: str
    disclaimer: str


# --- Alerts ---
class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: str
    asset_name: Optional[str] = None
    alert_category: str
    issue_key: str
    severity: str
    description: str
    first_detected_at: datetime
    latest_detected_at: datetime
    occurrence_count: int
    status: str
    resolved_at: Optional[datetime] = None
    work_order_id: Optional[int] = None
    work_order_code: Optional[str] = None


class AlertActionRequest(BaseModel):
    status: AlertStatusLiteral
    note: Optional[str] = None


# --- Work Orders & Maintenance ---
class WorkOrderCreate(BaseModel):
    asset_id: str
    alert_id: Optional[int] = None
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=3)
    priority: PriorityLiteral = "Medium"
    assigned_to_id: Optional[int] = None


class WorkOrderAssign(BaseModel):
    assigned_to_id: int
    priority: Optional[PriorityLiteral] = None


class WorkOrderUpdate(BaseModel):
    status: Optional[WorkOrderStatusLiteral] = None
    priority: Optional[PriorityLiteral] = None
    description: Optional[str] = None
    inspection_notes: Optional[str] = None
    repair_actions: Optional[str] = None
    maintenance_type: Optional[Literal["Preventive", "Corrective", "Inspection"]] = "Corrective"


class WorkOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    work_order_code: str
    asset_id: str
    asset_name: Optional[str] = None
    alert_id: Optional[int] = None
    title: str
    description: str
    priority: str
    status: str
    assigned_to_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    created_by_id: int
    created_by_name: Optional[str] = None
    inspection_notes: Optional[str] = None
    repair_actions: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class MaintenanceRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: str
    asset_name: Optional[str] = None
    work_order_id: Optional[int] = None
    work_order_code: Optional[str] = None
    performed_by_id: int
    performed_by_name: Optional[str] = None
    maintenance_type: str
    summary: str
    inspection_notes: Optional[str] = None
    repair_actions: Optional[str] = None
    performed_at: datetime
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: str
    details: Optional[str] = None
    created_at: datetime
