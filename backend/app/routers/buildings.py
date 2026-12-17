from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, get_current_user, require_roles
from app.database import get_db
from app.models import Building, User
from app.schemas import BuildingCreate, BuildingOut, BuildingUpdate
from app.services.audit_service import log_audit

router = APIRouter(prefix="/api/buildings", tags=["Buildings"])


@router.get("", response_model=list[BuildingOut])
def list_buildings(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return db.query(Building).order_by(Building.name.asc()).all()


@router.post("", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    existing = db.query(Building).filter(Building.code == payload.code.upper()).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Building code '{payload.code}' already exists.")
    building = Building(
        code=payload.code.upper(),
        name=payload.name,
        address=payload.address,
        floors=payload.floors,
    )
    db.add(building)
    db.flush()
    log_audit(
        db,
        user=admin,
        action="CREATE_BUILDING",
        entity_type="Building",
        entity_id=building.code,
        details=f"Created building {building.name}",
    )
    db.commit()
    db.refresh(building)
    return building


@router.put("/{building_id}", response_model=BuildingOut)
def update_building(
    building_id: int,
    payload: BuildingUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles(ROLE_ADMIN)),
):
    building = db.query(Building).filter(Building.id == building_id).first()
    if not building:
        raise HTTPException(status_code=404, detail="Building not found.")
    if payload.name is not None:
        building.name = payload.name
    if payload.address is not None:
        building.address = payload.address
    if payload.floors is not None:
        building.floors = payload.floors
    log_audit(
        db,
        user=admin,
        action="UPDATE_BUILDING",
        entity_type="Building",
        entity_id=building.code,
        details=f"Updated building {building.name}",
    )
    db.commit()
    db.refresh(building)
    return building
