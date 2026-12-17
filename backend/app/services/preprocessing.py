"""Dedicated data validation, preprocessing, quarantine, and stale-data detection service."""
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Asset, QuarantinedReading, SensorReading
from app.services.thresholds import get_effective_thresholds, get_system_config

SENSOR_PARAMETERS = ("temperature", "vibration", "pressure", "power_draw", "runtime_hours")


@dataclass
class ValidationResult:
    is_valid: bool
    is_duplicate: bool = False
    validation_reason: str | None = None
    parsed_timestamp: datetime | None = None
    quality_status: str = "valid"
    abnormal_flags: list[str] | None = None


def parse_utc_timestamp(ts_raw: str) -> datetime | None:
    if not ts_raw or not isinstance(ts_raw, str):
        return None
    cleaned = ts_raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(cleaned)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def validate_and_classify_reading(
    db: Session,
    *,
    asset_id: str,
    temperature: Any,
    vibration: Any,
    pressure: Any,
    power_draw: Any,
    runtime_hours: Any,
    timestamp_raw: Any,
    now_utc: datetime | None = None,
) -> ValidationResult:
    """
    Validate incoming sensor reading:
    - Asset existence & archive check
    - Timestamp parsing and future-clock-skew guard
    - Finite numeric checks
    - Physical / impossible operating limits (quarantine invalid, never send to ML)
    - Monotonic runtime hours guard (allow minor tolerance, reject large backward jumps)
    - Duplicate (asset_id, timestamp) check
    - Threshold abnormality classification (genuine abnormal readings ARE valid and retained!)
    """
    now = now_utc or datetime.now(timezone.utc)

    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        return ValidationResult(
            is_valid=False,
            validation_reason=f"Unknown asset_id '{asset_id}'. Asset must be registered before ingesting readings.",
        )
    if asset.is_archived:
        return ValidationResult(
            is_valid=False,
            validation_reason=f"Asset '{asset_id}' is archived and cannot accept new sensor readings.",
        )

    parsed_ts = parse_utc_timestamp(str(timestamp_raw))
    if parsed_ts is None:
        return ValidationResult(
            is_valid=False,
            validation_reason=f"Invalid timestamp format '{timestamp_raw}'. Expected ISO-8601 UTC timestamp.",
        )

    if parsed_ts > now + timedelta(minutes=15):
        return ValidationResult(
            is_valid=False,
            validation_reason=f"Timestamp '{parsed_ts.isoformat()}' is more than 15 minutes in the future.",
        )

    numeric_values: dict[str, float] = {}
    raw_map = {
        "temperature": temperature,
        "vibration": vibration,
        "pressure": pressure,
        "power_draw": power_draw,
        "runtime_hours": runtime_hours,
    }
    for param, raw_val in raw_map.items():
        try:
            val = float(raw_val)
        except (TypeError, ValueError):
            return ValidationResult(
                is_valid=False,
                parsed_timestamp=parsed_ts,
                validation_reason=f"Missing or non-numeric value for '{param}': {raw_val!r}.",
            )
        if math.isnan(val) or math.isinf(val):
            return ValidationResult(
                is_valid=False,
                parsed_timestamp=parsed_ts,
                validation_reason=f"Non-finite (NaN/Inf) value for '{param}'.",
            )
        numeric_values[param] = val

    # Duplicate timestamp detection
    existing_dup = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset_id, SensorReading.timestamp == parsed_ts)
        .first()
    )
    if existing_dup:
        return ValidationResult(
            is_valid=False,
            is_duplicate=True,
            parsed_timestamp=parsed_ts,
            validation_reason=f"Duplicate reading for asset '{asset_id}' at timestamp '{parsed_ts.isoformat()}'.",
        )

    # Physical / impossible value checks per asset type
    thresholds = get_effective_thresholds(db, asset.asset_type, asset.asset_id)
    for param, val in numeric_values.items():
        cfg = thresholds[param]
        if val < cfg["valid_min"] or val > cfg["valid_max"]:
            return ValidationResult(
                is_valid=False,
                parsed_timestamp=parsed_ts,
                validation_reason=(
                    f"Impossible/out-of-bounds sensor value for {asset.asset_type} '{param}': "
                    f"{val} {cfg['unit']} (valid physical range: {cfg['valid_min']} to {cfg['valid_max']} {cfg['unit']})."
                ),
            )

    # Runtime hours cannot decrease significantly compared to an earlier reading
    prev_reading = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset_id, SensorReading.timestamp < parsed_ts)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if prev_reading and numeric_values["runtime_hours"] < prev_reading.runtime_hours - 1.0:
        return ValidationResult(
            is_valid=False,
            parsed_timestamp=parsed_ts,
            validation_reason=(
                f"Impossible runtime_hours regression: {numeric_values['runtime_hours']} hrs is lower than "
                f"previous reading {prev_reading.runtime_hours} hrs at {ensure_utc(prev_reading.timestamp).isoformat()}."
            ),
        )

    # Classify genuine abnormal readings (stored as valid data for health scoring & ML failure detection!)
    abnormal_flags: list[str] = []
    for param in ("temperature", "vibration", "pressure", "power_draw"):
        val = numeric_values[param]
        cfg = thresholds[param]
        if val >= cfg["critical_max"] or (cfg.get("critical_min") is not None and val <= cfg["critical_min"]):
            abnormal_flags.append(f"{param}:critical")
        elif val >= cfg["warning_max"] or (cfg.get("warning_min") is not None and val <= cfg["warning_min"]):
            abnormal_flags.append(f"{param}:warning")

    quality_status = "abnormal" if abnormal_flags else "valid"
    return ValidationResult(
        is_valid=True,
        parsed_timestamp=parsed_ts,
        quality_status=quality_status,
        abnormal_flags=abnormal_flags,
    )


def quarantine_reading(
    db: Session,
    *,
    asset_id: str | None,
    timestamp_raw: str | None,
    raw_payload: dict[str, Any],
    validation_reason: str,
    source: str,
) -> QuarantinedReading:
    row = QuarantinedReading(
        asset_id=asset_id,
        timestamp_raw=timestamp_raw,
        raw_payload=json.dumps(raw_payload, default=str),
        validation_reason=validation_reason[:500],
        source=source,
    )
    db.add(row)
    db.flush()
    return row


def check_staleness(
    db: Session,
    latest_reading: SensorReading | None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Detect stale or missing sensor readings using configurable expected sampling interval."""
    now = now_utc or datetime.now(timezone.utc)
    cfg = get_system_config(db)
    stale_minutes = int(cfg["stale_interval_minutes"])

    if latest_reading is None:
        return {
            "is_stale": True,
            "has_readings": False,
            "minutes_since_last_reading": None,
            "stale_interval_minutes": stale_minutes,
            "message": "No valid sensor readings recorded for this asset.",
        }

    ts = ensure_utc(latest_reading.timestamp)
    age_minutes = max(0.0, (now - ts).total_seconds() / 60.0)
    is_stale = age_minutes > stale_minutes
    return {
        "is_stale": is_stale,
        "has_readings": True,
        "latest_timestamp": ts,
        "minutes_since_last_reading": round(age_minutes, 1),
        "stale_interval_minutes": stale_minutes,
        "message": (
            f"Stale sensor data: latest reading is {round(age_minutes, 1)} minutes old "
            f"(exceeds {stale_minutes}-minute threshold). Old readings are not treated as current."
            if is_stale
            else "Sensor telemetry is current."
        ),
    }
