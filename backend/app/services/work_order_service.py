"""Work order lifecycle, role enforcement, and maintenance record creation service."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.auth import ROLE_TECHNICIAN
from app.models import Alert, Asset, MaintenanceRecord, User, WorkOrder
from app.services.audit_service import log_audit


def _next_work_order_code(db: Session) -> str:
    last = db.query(WorkOrder).order_by(WorkOrder.id.desc()).first()
    next_num = (last.id + 1) if last else 1
    year = datetime.now(timezone.utc).year
    return f"WO-{year}-{next_num:04d}"


def create_work_order(
    db: Session,
    *,
    asset_id: str,
    title: str,
    description: str,
    priority: str,
    created_by: User,
    alert_id: int | None = None,
    assigned_to_id: int | None = None,
) -> WorkOrder:
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")

    alert: Alert | None = None
    if alert_id is not None:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")
        if alert.asset_id != asset_id:
            raise HTTPException(status_code=400, detail="Alert asset_id does not match work order asset_id.")
        # Prevent duplicate active work order for the same alert
        if alert.work_order_id is not None:
            existing_wo = db.query(WorkOrder).filter(WorkOrder.id == alert.work_order_id).first()
            if existing_wo and existing_wo.status not in ("Completed", "Cancelled"):
                raise HTTPException(
                    status_code=409,
                    detail=f"Alert {alert_id} is already linked to active work order {existing_wo.work_order_code}.",
                )

    initial_status = "Open"
    if assigned_to_id is not None:
        assignee = db.query(User).filter(User.id == assigned_to_id, User.is_active.is_(True)).first()
        if not assignee:
            raise HTTPException(status_code=404, detail="Assigned user not found or inactive.")
        if assignee.role != ROLE_TECHNICIAN:
            raise HTTPException(status_code=400, detail="Work orders can only be assigned to a Technician.")
        initial_status = "Assigned"

    wo = WorkOrder(
        work_order_code=_next_work_order_code(db),
        asset_id=asset_id,
        alert_id=alert_id,
        title=title,
        description=description,
        priority=priority,
        status=initial_status,
        assigned_to_id=assigned_to_id,
        created_by_id=created_by.id,
    )
    db.add(wo)
    db.flush()

    if alert is not None:
        alert.work_order_id = wo.id
        if alert.status == "Open":
            alert.status = "Acknowledged"

    log_audit(
        db,
        user=created_by,
        action="CREATE_WORK_ORDER",
        entity_type="WorkOrder",
        entity_id=wo.work_order_code,
        details=f"Created work order for {asset_id} (priority={priority}, alert_id={alert_id})",
    )
    return wo


def assign_work_order(
    db: Session,
    *,
    wo: WorkOrder,
    assigned_to_id: int,
    actor: User,
    priority: str | None = None,
) -> WorkOrder:
    if wo.status in ("Completed", "Cancelled"):
        raise HTTPException(status_code=400, detail=f"Cannot assign a {wo.status} work order.")

    assignee = db.query(User).filter(User.id == assigned_to_id, User.is_active.is_(True)).first()
    if not assignee:
        raise HTTPException(status_code=404, detail="Technician not found or inactive.")
    if assignee.role != ROLE_TECHNICIAN:
        raise HTTPException(status_code=400, detail="Work orders can only be assigned to a Technician.")

    wo.assigned_to_id = assignee.id
    if wo.status == "Open":
        wo.status = "Assigned"
    if priority:
        wo.priority = priority

    log_audit(
        db,
        user=actor,
        action="ASSIGN_WORK_ORDER",
        entity_type="WorkOrder",
        entity_id=wo.work_order_code,
        details=f"Assigned to {assignee.full_name} ({assignee.email})",
    )
    return wo


def update_work_order(
    db: Session,
    *,
    wo: WorkOrder,
    actor: User,
    new_status: str | None = None,
    priority: str | None = None,
    description: str | None = None,
    inspection_notes: str | None = None,
    repair_actions: str | None = None,
    maintenance_type: str = "Corrective",
) -> WorkOrder:
    # Technicians can only update work orders explicitly assigned to them
    if actor.role == ROLE_TECHNICIAN:
        if wo.assigned_to_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Technicians can only update work orders assigned to them.",
            )
        if new_status == "Cancelled":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Technicians cannot cancel work orders.",
            )

    if wo.status in ("Completed", "Cancelled") and new_status and new_status != wo.status:
        raise HTTPException(status_code=400, detail=f"Work order is already {wo.status}.")

    now = datetime.now(timezone.utc)
    if priority and actor.role != ROLE_TECHNICIAN:
        wo.priority = priority
    if description and actor.role != ROLE_TECHNICIAN:
        wo.description = description
    if inspection_notes is not None:
        wo.inspection_notes = inspection_notes
    if repair_actions is not None:
        wo.repair_actions = repair_actions

    if new_status:
        if new_status == "In Progress":
            if wo.started_at is None:
                wo.started_at = now
            wo.status = "In Progress"
            asset = db.query(Asset).filter(Asset.asset_id == wo.asset_id).first()
            if asset and asset.operational_status == "Operational":
                asset.operational_status = "Under Maintenance"

        elif new_status == "Completed":
            if not (wo.inspection_notes or "").strip() and not (wo.repair_actions or "").strip():
                raise HTTPException(
                    status_code=400,
                    detail="Please provide inspection_notes or repair_actions before completing a work order.",
                )
            wo.status = "Completed"
            if wo.started_at is None:
                wo.started_at = now
            wo.completed_at = now

            # Create MaintenanceRecord and update asset maintenance history
            # IMPORTANT: Do NOT automatically mark the asset health score as Good/healthy!
            # Only actual new valid sensor readings determine the asset's health score.
            asset = db.query(Asset).filter(Asset.asset_id == wo.asset_id).first()
            if asset:
                asset.last_maintenance_date = now.date()
                if asset.operational_status == "Under Maintenance":
                    asset.operational_status = "Operational"

            record = MaintenanceRecord(
                asset_id=wo.asset_id,
                work_order_id=wo.id,
                performed_by_id=actor.id,
                maintenance_type=maintenance_type or "Corrective",
                summary=wo.title,
                inspection_notes=wo.inspection_notes,
                repair_actions=wo.repair_actions,
                performed_at=now,
            )
            db.add(record)

            # Link and resolve associated alert if present
            if wo.alert_id:
                alert = db.query(Alert).filter(Alert.id == wo.alert_id).first()
                if alert and alert.status != "Resolved":
                    alert.status = "Resolved"
                    alert.resolved_at = now
                    alert.resolved_by_id = actor.id

        elif new_status == "Cancelled":
            wo.status = "Cancelled"
        else:
            wo.status = new_status

    log_audit(
        db,
        user=actor,
        action="UPDATE_WORK_ORDER",
        entity_type="WorkOrder",
        entity_id=wo.work_order_code,
        details=f"Updated work order status={wo.status}",
    )
    return wo
