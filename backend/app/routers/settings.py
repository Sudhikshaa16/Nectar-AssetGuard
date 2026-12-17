from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, get_current_user, require_roles
from app.database import get_db
from app.models import AssetThreshold, SystemSetting, User
from app.schemas import AssetThresholdOut, AssetThresholdUpdate, SystemSettingsUpdate
from app.services.audit_service import log_audit
from app.services.thresholds import get_system_config

router = APIRouter(prefix="/api/settings", tags=["Settings & Thresholds"])


@router.get("/thresholds", response_model=list[AssetThresholdOut])
def list_thresholds(
    asset_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(AssetThreshold)
    if asset_type:
        q = q.filter(AssetThreshold.asset_type == asset_type)
    return q.order_by(AssetThreshold.asset_type.asc(), AssetThreshold.parameter.asc()).all()


@router.put("/thresholds/{threshold_id}", response_model=AssetThresholdOut)
def update_threshold(
    threshold_id: int,
    payload: AssetThresholdUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    row = db.query(AssetThreshold).filter(AssetThreshold.id == threshold_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Threshold configuration not found.")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, val)
    if row.normal_min >= row.normal_max:
        raise HTTPException(status_code=400, detail="normal_min must be strictly less than normal_max.")
    if row.valid_min >= row.valid_max:
        raise HTTPException(status_code=400, detail="valid_min must be strictly less than valid_max.")
    log_audit(
        db,
        user=admin,
        action="UPDATE_THRESHOLD",
        entity_type="AssetThreshold",
        entity_id=f"{row.asset_type}:{row.parameter}",
        details=f"Updated normal=({row.normal_min},{row.normal_max}), warning_max={row.warning_max}, critical_max={row.critical_max}",
    )
    db.commit()
    db.refresh(row)
    return row


@router.get("/system")
def get_system_settings(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    rows = db.query(SystemSetting).all()
    return {
        "config": get_system_config(db),
        "items": [
            {"key": r.key, "value": r.value, "description": r.description, "updated_at": r.updated_at}
            for r in rows
        ],
    }


@router.put("/system")
def update_system_settings(
    payload: SystemSettingsUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if row:
            row.value = str(val)
        else:
            db.add(SystemSetting(key=key, value=str(val)))
    log_audit(
        db,
        user=admin,
        action="UPDATE_SYSTEM_SETTINGS",
        entity_type="SystemSetting",
        entity_id="global",
        details=f"Updated settings: {updates}",
    )
    db.commit()
    return {"config": get_system_config(db)}
