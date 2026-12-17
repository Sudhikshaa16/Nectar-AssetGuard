"""
Alert generation, deduplication, and lifecycle service.

Deduplication rule:
Repeated detections for the same (asset_id, issue_key) where an alert is currently
Open, Acknowledged, or Reopened update `latest_detected_at` and increment `occurrence_count`
rather than creating duplicate alerts or duplicate work orders.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Alert, Asset, Prediction, SensorReading
from app.services.thresholds import get_system_config


SEVERITY_RANK = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}


def _upsert_alert(
    db: Session,
    *,
    asset: Asset,
    alert_category: str,
    issue_key: str,
    severity: str,
    description: str,
    now: datetime,
) -> tuple[Alert, str]:
    """Create, deduplicate active, or reopen recently resolved alert for (asset_id, issue_key)."""
    active = (
        db.query(Alert)
        .filter(
            Alert.asset_id == asset.asset_id,
            Alert.issue_key == issue_key,
            Alert.status.in_(["Open", "Acknowledged", "Reopened"]),
        )
        .order_by(Alert.id.desc())
        .first()
    )

    if active:
        active.latest_detected_at = now
        active.occurrence_count += 1
        active.description = description
        if SEVERITY_RANK.get(severity, 0) > SEVERITY_RANK.get(active.severity, 0):
            active.severity = severity
        db.flush()
        return active, "deduplicated"

    # Check if there was a previously Resolved alert for this exact issue key -> reopen it
    resolved_prev = (
        db.query(Alert)
        .filter(
            Alert.asset_id == asset.asset_id,
            Alert.issue_key == issue_key,
            Alert.status == "Resolved",
        )
        .order_by(Alert.id.desc())
        .first()
    )
    if resolved_prev:
        resolved_prev.status = "Reopened"
        resolved_prev.resolved_at = None
        resolved_prev.resolved_by_id = None
        resolved_prev.latest_detected_at = now
        resolved_prev.occurrence_count += 1
        resolved_prev.severity = severity
        resolved_prev.description = description
        db.flush()
        return resolved_prev, "reopened"

    created = Alert(
        asset_id=asset.asset_id,
        alert_category=alert_category,
        issue_key=issue_key,
        severity=severity,
        description=description,
        first_detected_at=now,
        latest_detected_at=now,
        occurrence_count=1,
        status="Open",
    )
    db.add(created)
    db.flush()
    return created, "created"


def evaluate_and_trigger_alerts(
    db: Session,
    *,
    asset: Asset,
    reading: SensorReading | None,
    prediction: Prediction | None,
    abnormal_flags: list[str] | None = None,
    now_utc: datetime | None = None,
) -> list[dict]:
    """Evaluate health, ML risk, abnormal sensors, and stale telemetry to trigger/deduplicate alerts."""
    now = now_utc or datetime.now(timezone.utc)
    sys_cfg = get_system_config(db)
    high_risk_cutoff = float(sys_cfg["high_risk_threshold"])
    triggered: list[dict] = []

    # 1. Critical health score
    if asset.health_band == "Critical" and asset.current_health_score is not None:
        alert, action = _upsert_alert(
            db,
            asset=asset,
            alert_category="critical_health",
            issue_key="critical_health",
            severity="Critical",
            description=(
                f"{asset.name} ({asset.asset_id}) health score dropped to {asset.current_health_score}/100 "
                "(Critical band)."
            ),
            now=now,
        )
        triggered.append({"id": alert.id, "issue_key": alert.issue_key, "action": action, "severity": alert.severity})

    # 2. High model-estimated failure risk
    if (
        prediction is not None
        and prediction.status == "ok"
        and prediction.failure_probability is not None
        and prediction.failure_probability >= high_risk_cutoff
    ):
        pct = round(prediction.failure_probability * 100, 1)
        sev = "Critical" if prediction.failure_probability >= 0.85 else "High"
        alert, action = _upsert_alert(
            db,
            asset=asset,
            alert_category="high_failure_risk",
            issue_key="high_failure_risk",
            severity=sev,
            description=(
                f"Model-estimated {prediction.prediction_horizon_hours}h failure risk for {asset.asset_id} "
                f"reached {pct}% ({prediction.prediction_result})."
            ),
            now=now,
        )
        triggered.append({"id": alert.id, "issue_key": alert.issue_key, "action": action, "severity": alert.severity})

    # 3. Abnormal sensor readings
    if abnormal_flags and reading is not None:
        for flag in abnormal_flags:
            param, level = flag.split(":", 1)
            sev = "High" if level == "critical" else "Medium"
            val = getattr(reading, param, None)
            alert, action = _upsert_alert(
                db,
                asset=asset,
                alert_category="abnormal_sensor",
                issue_key=f"abnormal_{param}",
                severity=sev,
                description=(
                    f"Abnormal {param.replace('_', ' ')} detected on {asset.asset_id}: "
                    f"{val} ({level} threshold breached)."
                ),
                now=now,
            )
            triggered.append({"id": alert.id, "issue_key": alert.issue_key, "action": action, "severity": alert.severity})

    # 4. Stale sensor data
    if prediction is not None and prediction.status == "stale_data":
        alert, action = _upsert_alert(
            db,
            asset=asset,
            alert_category="stale_data",
            issue_key="stale_data",
            severity="Medium",
            description=prediction.status_message or f"Stale sensor telemetry detected for {asset.asset_id}.",
            now=now,
        )
        triggered.append({"id": alert.id, "issue_key": alert.issue_key, "action": action, "severity": alert.severity})

    return triggered
