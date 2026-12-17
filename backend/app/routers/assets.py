import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, get_current_user, require_roles
from app.database import get_db
from app.models import Alert, Asset, Building, MaintenanceRecord, Prediction, SensorReading, User, WorkOrder
from app.schemas import AssetCreate, AssetOut, AssetUpdate
from app.services.audit_service import log_audit
from app.services.preprocessing import check_staleness

router = APIRouter(prefix="/api/assets", tags=["Assets"])


def _to_asset_out(asset: Asset) -> AssetOut:
    data = AssetOut.model_validate(asset)
    data.building_name = asset.building.name if asset.building else None
    return data


@router.get("", response_model=list[AssetOut])
def list_assets(
    search: Optional[str] = Query(None),
    asset_type: Optional[str] = Query(None),
    building_id: Optional[int] = Query(None),
    health_band: Optional[str] = Query(None),
    operational_status: Optional[str] = Query(None),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Asset)
    if not include_archived:
        q = q.filter(Asset.is_archived.is_(False))
    if asset_type:
        q = q.filter(Asset.asset_type == asset_type)
    if building_id:
        q = q.filter(Asset.building_id == building_id)
    if health_band:
        q = q.filter(Asset.health_band == health_band)
    if operational_status:
        q = q.filter(Asset.operational_status == operational_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Asset.asset_id.ilike(like),
                Asset.name.ilike(like),
                Asset.location.ilike(like),
                Asset.manufacturer.ilike(like),
                Asset.model.ilike(like),
            )
        )
    assets = q.order_by(Asset.created_at.desc()).all()
    return [_to_asset_out(a) for a in assets]


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    existing = db.query(Asset).filter(Asset.asset_id == payload.asset_id.upper()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Asset ID '{payload.asset_id}' already exists.")
    building = db.query(Building).filter(Building.id == payload.building_id).first()
    if not building:
        raise HTTPException(status_code=404, detail=f"Building ID {payload.building_id} not found.")

    asset = Asset(
        asset_id=payload.asset_id.upper(),
        name=payload.name,
        asset_type=payload.asset_type,
        building_id=payload.building_id,
        location=payload.location,
        manufacturer=payload.manufacturer,
        model=payload.model,
        installation_date=payload.installation_date,
        operational_status=payload.operational_status,
        last_maintenance_date=payload.last_maintenance_date,
        health_band="Insufficient Data",
        health_trend="Unknown",
    )
    db.add(asset)
    db.flush()
    log_audit(
        db,
        user=admin,
        action="CREATE_ASSET",
        entity_type="Asset",
        entity_id=asset.asset_id,
        details=f"Registered {asset.asset_type} '{asset.name}' in building {building.code}",
    )
    db.commit()
    db.refresh(asset)
    return _to_asset_out(asset)


@router.get("/{asset_id}")
def get_asset_detail(
    asset_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")

    readings = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset_id)
        .order_by(SensorReading.timestamp.desc())
        .limit(50)
        .all()
    )
    latest_reading = readings[0] if readings else None
    staleness = check_staleness(db, latest_reading)

    predictions = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.prediction_timestamp.desc())
        .limit(10)
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.asset_id == asset_id)
        .order_by(Alert.latest_detected_at.desc())
        .limit(20)
        .all()
    )
    work_orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.asset_id == asset_id)
        .order_by(WorkOrder.created_at.desc())
        .limit(20)
        .all()
    )
    maintenance_records = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.asset_id == asset_id)
        .order_by(MaintenanceRecord.performed_at.desc())
        .limit(20)
        .all()
    )

    return {
        "asset": _to_asset_out(asset),
        "staleness": staleness,
        "sensor_readings": [
            {
                "id": r.id,
                "asset_id": r.asset_id,
                "temperature": r.temperature,
                "vibration": r.vibration,
                "pressure": r.pressure,
                "power_draw": r.power_draw,
                "runtime_hours": r.runtime_hours,
                "timestamp": r.timestamp,
                "quality_status": r.quality_status,
                "abnormal_flags": json.loads(r.abnormal_flags or "[]"),
                "source": r.source,
            }
            for r in reversed(readings)
        ],
        "predictions": [
            {
                "id": p.id,
                "asset_id": p.asset_id,
                "prediction_timestamp": p.prediction_timestamp,
                "latest_reading_timestamp": p.latest_reading_timestamp,
                "failure_probability": p.failure_probability,
                "prediction_horizon_hours": p.prediction_horizon_hours,
                "model_version": p.model_version,
                "prediction_result": p.prediction_result,
                "status": p.status,
                "status_message": p.status_message,
                "is_probability_estimate": p.is_probability_estimate,
                "rul_hours": p.rul_hours,
                "rul_lower_hours": p.rul_lower_hours,
                "rul_upper_hours": p.rul_upper_hours,
                "rul_method": p.rul_method,
                "rul_uncertainty_note": p.rul_uncertainty_note,
                "health_score": p.health_score,
                "health_band": p.health_band,
                "explanation": json.loads(p.explanation_json or "{}"),
            }
            for p in predictions
        ],
        "alerts": [
            {
                "id": al.id,
                "asset_id": al.asset_id,
                "alert_category": al.alert_category,
                "issue_key": al.issue_key,
                "severity": al.severity,
                "description": al.description,
                "first_detected_at": al.first_detected_at,
                "latest_detected_at": al.latest_detected_at,
                "occurrence_count": al.occurrence_count,
                "status": al.status,
                "work_order_id": al.work_order_id,
            }
            for al in alerts
        ],
        "work_orders": [
            {
                "id": w.id,
                "work_order_code": w.work_order_code,
                "title": w.title,
                "priority": w.priority,
                "status": w.status,
                "assigned_to_name": w.assigned_to.full_name if w.assigned_to else None,
                "created_at": w.created_at,
                "completed_at": w.completed_at,
            }
            for w in work_orders
        ],
        "maintenance_records": [
            {
                "id": m.id,
                "maintenance_type": m.maintenance_type,
                "summary": m.summary,
                "inspection_notes": m.inspection_notes,
                "repair_actions": m.repair_actions,
                "performed_by_name": m.performed_by.full_name if m.performed_by else None,
                "performed_at": m.performed_at,
            }
            for m in maintenance_records
        ],
    }


@router.put("/{asset_id}", response_model=AssetOut)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        if field == "building_id":
            b = db.query(Building).filter(Building.id == val).first()
            if not b:
                raise HTTPException(status_code=404, detail=f"Building ID {val} not found.")
        setattr(asset, field, val)
    log_audit(
        db,
        user=admin,
        action="UPDATE_ASSET",
        entity_type="Asset",
        entity_id=asset.asset_id,
        details=f"Updated asset details ({asset.operational_status})",
    )
    db.commit()
    db.refresh(asset)
    return _to_asset_out(asset)


@router.post("/{asset_id}/archive", response_model=AssetOut)
def archive_asset(
    asset_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    """Archive an asset without deleting its historical sensor, prediction, or maintenance records."""
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")
    asset.is_archived = True
    asset.archived_at = datetime.now(timezone.utc)
    asset.operational_status = "Archived"
    log_audit(
        db,
        user=admin,
        action="ARCHIVE_ASSET",
        entity_type="Asset",
        entity_id=asset.asset_id,
        details="Asset archived while preserving all historical telemetry, predictions, and maintenance records.",
    )
    db.commit()
    db.refresh(asset)
    return _to_asset_out(asset)
