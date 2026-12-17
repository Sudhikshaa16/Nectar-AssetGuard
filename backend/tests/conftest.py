import os
import tempfile
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.auth import ROLE_ADMIN, ROLE_MANAGER, ROLE_TECHNICIAN, hash_password
from app.database import Base, get_db
from app.main import app
from app.models import Asset, Building, User
from app.services.ml_service import model_registry
from app.services.thresholds import ensure_default_thresholds_and_settings


@pytest.fixture(scope="function")
def db_session():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite:///{path}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    model_registry.ensure_loaded()

    db = TestingSessionLocal()
    ensure_default_thresholds_and_settings(db)

    admin = User(full_name="Admin User", email="admin@assetguard.demo", hashed_password=hash_password("Admin@1234"), role=ROLE_ADMIN)
    manager = User(full_name="Manager User", email="manager@assetguard.demo", hashed_password=hash_password("Manager@1234"), role=ROLE_MANAGER)
    tech1 = User(full_name="Tech One", email="technician@assetguard.demo", hashed_password=hash_password("Tech@1234"), role=ROLE_TECHNICIAN)
    tech2 = User(full_name="Tech Two", email="elena.tech@assetguard.demo", hashed_password=hash_password("Tech@1234"), role=ROLE_TECHNICIAN)
    db.add_all([admin, manager, tech1, tech2])
    db.flush()

    bldg = Building(code="TEST-B1", name="Test Plant", address="100 Lab Way", floors=2)
    db.add(bldg)
    db.flush()

    pump = Asset(
        asset_id="PUMP-001",
        name="Primary Booster Pump",
        asset_type="Water Pump",
        building_id=bldg.id,
        location="Bay 1",
        manufacturer="Grundfos",
        model="CRN-95",
        installation_date=date(2023, 1, 1),
        operational_status="Operational",
        health_band="Insufficient Data",
        health_trend="Unknown",
    )
    chiller = Asset(
        asset_id="CHILL-001",
        name="Main Chiller",
        asset_type="Chiller",
        building_id=bldg.id,
        location="Plant Room",
        manufacturer="Trane",
        model="CVHF",
        installation_date=date(2022, 6, 1),
        operational_status="Operational",
        health_band="Insufficient Data",
        health_trend="Unknown",
    )
    new_asset = Asset(
        asset_id="PUMP-NEW",
        name="Brand New Unmonitored Pump",
        asset_type="Water Pump",
        building_id=bldg.id,
        location="Bay 9",
        manufacturer="Grundfos",
        model="CRN-10",
        installation_date=date(2026, 12, 1),
        operational_status="Operational",
        health_band="Insufficient Data",
        health_trend="Unknown",
    )
    db.add_all([pump, chiller, new_asset])
    db.commit()

    try:
        yield db
    finally:
        db.close()
        engine.dispose()
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture(scope="function")
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
