from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, get_current_user, require_roles
from app.database import get_db
from app.models import AuditLog, MaintenanceRecord, User
from app.schemas import AuditLogOut, MaintenanceRecordOut

router = APIRouter(prefix="/api", tags=["Maintenance & Audit"])


@router.get("/maintenance", response_model=list[MaintenanceRecordOut])
def list_maintenance_records(
    asset_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(MaintenanceRecord)
    if asset_id:
        q = q.filter(MaintenanceRecord.asset_id == asset_id)
    rows = q.order_by(MaintenanceRecord.performed_at.desc()).limit(limit).all()
    return [
        MaintenanceRecordOut(
            id=m.id,
            asset_id=m.asset_id,
            asset_name=m.asset.name if m.asset else None,
            work_order_id=m.work_order_id,
            work_order_code=m.work_order.work_order_code if m.work_order else None,
            performed_by_id=m.performed_by_id,
            performed_by_name=m.performed_by.full_name if m.performed_by else None,
            maintenance_type=m.maintenance_type,
            summary=m.summary,
            inspection_notes=m.inspection_notes,
            repair_actions=m.repair_actions,
            performed_at=m.performed_at,
            created_at=m.created_at,
        )
        for m in rows
    ]


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
