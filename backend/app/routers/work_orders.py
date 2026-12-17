from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, ROLE_TECHNICIAN, get_current_user, require_roles
from app.database import get_db
from app.models import User, WorkOrder
from app.schemas import WorkOrderAssign, WorkOrderCreate, WorkOrderOut, WorkOrderUpdate
from app.services.work_order_service import assign_work_order, create_work_order, update_work_order

router = APIRouter(prefix="/api/work-orders", tags=["Work Orders"])


def _to_wo_out(wo: WorkOrder) -> WorkOrderOut:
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


@router.get("", response_model=list[WorkOrderOut])
def list_work_orders(
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    asset_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(WorkOrder)
    # Backend RBAC: Technicians can only view work orders assigned to them
    if current_user.role == ROLE_TECHNICIAN:
        q = q.filter(WorkOrder.assigned_to_id == current_user.id)
    if status_filter:
        q = q.filter(WorkOrder.status == status_filter)
    if priority:
        q = q.filter(WorkOrder.priority == priority)
    if asset_id:
        q = q.filter(WorkOrder.asset_id == asset_id)
    rows = q.order_by(WorkOrder.created_at.desc()).all()
    return [_to_wo_out(w) for w in rows]


@router.get("/{wo_id}", response_model=WorkOrderOut)
def get_work_order(
    wo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found.")
    if current_user.role == ROLE_TECHNICIAN and wo.assigned_to_id != current_user.id:
        raise HTTPException(status_code=403, detail="Technicians can only view assigned work orders.")
    return _to_wo_out(wo)


@router.post("", response_model=WorkOrderOut, status_code=status.HTTP_201_CREATED)
def create_new_work_order(
    payload: WorkOrderCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    wo = create_work_order(
        db,
        asset_id=payload.asset_id.upper(),
        alert_id=payload.alert_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        created_by=actor,
        assigned_to_id=payload.assigned_to_id,
    )
    db.commit()
    db.refresh(wo)
    return _to_wo_out(wo)


@router.patch("/{wo_id}/assign", response_model=WorkOrderOut)
def assign_existing_work_order(
    wo_id: int,
    payload: WorkOrderAssign,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found.")
    assign_work_order(
        db,
        wo=wo,
        assigned_to_id=payload.assigned_to_id,
        actor=actor,
        priority=payload.priority,
    )
    db.commit()
    db.refresh(wo)
    return _to_wo_out(wo)


@router.patch("/{wo_id}", response_model=WorkOrderOut)
def update_existing_work_order(
    wo_id: int,
    payload: WorkOrderUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    wo = db.query(WorkOrder).filter(WorkOrder.id == wo_id).first()
    if not wo:
        raise HTTPException(status_code=404, detail="Work order not found.")
    update_work_order(
        db,
        wo=wo,
        actor=actor,
        new_status=payload.status,
        priority=payload.priority,
        description=payload.description,
        inspection_notes=payload.inspection_notes,
        repair_actions=payload.repair_actions,
        maintenance_type=payload.maintenance_type or "Corrective",
    )
    db.commit()
    db.refresh(wo)
    return _to_wo_out(wo)
