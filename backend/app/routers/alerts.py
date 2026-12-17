from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, get_current_user, require_roles
from app.database import get_db
from app.models import Alert, User
from app.schemas import AlertActionRequest, AlertOut, WorkOrderCreate, WorkOrderOut
from app.services.audit_service import log_audit
from app.services.work_order_service import create_work_order

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


def _to_alert_out(a: Alert) -> AlertOut:
    return AlertOut(
        id=a.id,
        asset_id=a.asset_id,
        asset_name=a.asset.name if a.asset else None,
        alert_category=a.alert_category,
        issue_key=a.issue_key,
        severity=a.severity,
        description=a.description,
        first_detected_at=a.first_detected_at,
        latest_detected_at=a.latest_detected_at,
        occurrence_count=a.occurrence_count,
        status=a.status,
        resolved_at=a.resolved_at,
        work_order_id=a.work_order_id,
        work_order_code=a.work_order.work_order_code if a.work_order else None,
    )


@router.get("", response_model=list[AlertOut])
def list_alerts(
    status_filter: Optional[str] = Query(None, alias="status"),
    severity: Optional[str] = Query(None),
    asset_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Alert)
    if status_filter:
        q = q.filter(Alert.status == status_filter)
    if severity:
        q = q.filter(Alert.severity == severity)
    if asset_id:
        q = q.filter(Alert.asset_id == asset_id)
    rows = q.order_by(Alert.latest_detected_at.desc()).all()
    return [_to_alert_out(a) for a in rows]


@router.patch("/{alert_id}/status", response_model=AlertOut)
def update_alert_status(
    alert_id: int,
    payload: AlertActionRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    alert.status = payload.status
    if payload.status == "Resolved":
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_by_id = actor.id
    elif payload.status in ("Open", "Reopened"):
        alert.resolved_at = None
        alert.resolved_by_id = None

    log_audit(
        db,
        user=actor,
        action="UPDATE_ALERT_STATUS",
        entity_type="Alert",
        entity_id=str(alert.id),
        details=f"Changed status to {payload.status}. {payload.note or ''}".strip(),
    )
    db.commit()
    db.refresh(alert)
    return _to_alert_out(alert)


@router.post("/{alert_id}/work-order", response_model=WorkOrderOut, status_code=status.HTTP_201_CREATED)
def create_work_order_from_alert(
    alert_id: int,
    assigned_to_id: Optional[int] = None,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")

    wo = create_work_order(
        db,
        asset_id=alert.asset_id,
        alert_id=alert.id,
        title=f"[{alert.severity}] Resolve {alert.issue_key.replace('_', ' ')} on {alert.asset_id}",
        description=alert.description,
        priority=alert.severity if alert.severity in ("Critical", "High", "Medium", "Low") else "High",
        created_by=actor,
        assigned_to_id=assigned_to_id,
    )
    db.commit()
    db.refresh(wo)
    return WorkOrderOut(
        id=wo.id,
        work_order_code=wo.work_order_code,
        asset_id=wo.asset_id,
        asset_name=wo.asset.name if wo.asset else None,
        alert_id=wo.alert_id,
        title=wo.title,
        description=wo.description,
        priority=wo.priority,
        status=wo.status,
        assigned_to_id=wo.assigned_to_id,
        assigned_to_name=wo.assigned_to.full_name if wo.assigned_to else None,
        created_by_id=wo.created_by_id,
        created_by_name=wo.created_by.full_name if wo.created_by else None,
        inspection_notes=wo.inspection_notes,
        repair_actions=wo.repair_actions,
        started_at=wo.started_at,
        completed_at=wo.completed_at,
        created_at=wo.created_at,
        updated_at=wo.updated_at,
    )
