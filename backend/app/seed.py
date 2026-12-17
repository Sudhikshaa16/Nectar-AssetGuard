"""Idempotent database seeding for Nectar AssetGuard demo environment."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, ROLE_TECHNICIAN, hash_password
from app.models import Asset, Building, MaintenanceRecord, SensorReading, User, WorkOrder
from app.services.alert_service import evaluate_and_trigger_alerts
from app.services.ml_service import run_asset_assessment
from app.services.preprocessing import parse_utc_timestamp, validate_and_classify_reading
from app.services.thresholds import ensure_default_thresholds_and_settings
from app.simulator.generate_readings import generate_demo_readings


def seed_database(db: Session) -> None:
    ensure_default_thresholds_and_settings(db)

    # 1. Seed Users (Admin, Maintenance Manager, Technicians)
    demo_users = [
        ("Sudhikshaa", "admin@assetguard.demo", "Admin@1234", ROLE_ADMIN),
        ("Priya", "manager@assetguard.demo", "Manager@1234", ROLE_MANAGER),
        ("Rose", "technician@assetguard.demo", "Tech@1234", ROLE_TECHNICIAN),
        ("Jasmine", "elena.tech@assetguard.demo", "Tech@1234", ROLE_TECHNICIAN),
    ]
    users_by_email: dict[str, User] = {}
    for full_name, email, raw_pw, role in demo_users:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            user = User(
                full_name=full_name,
                email=email,
                hashed_password=hash_password(raw_pw),
                role=role,
                is_active=True,
            )
            db.add(user)
            db.flush()
        users_by_email[email] = user

    # 2. Seed Buildings
    b1 = db.query(Building).filter(Building.code == "HQ-NORTH").first()
    if not b1:
        b1 = Building(
            code="HQ-NORTH",
            name="North Innovation Tower",
            address="450 Tech Park Blvd",
            floors=18,
        )
        db.add(b1)
        db.flush()

    b2 = db.query(Building).filter(Building.code == "PLANT-B").first()
    if not b2:
        b2 = Building(
            code="PLANT-B",
            name="Central Utility Plant B",
            address="462 Tech Park Blvd",
            floors=3,
        )
        db.add(b2)
        db.flush()

    # 3. Seed Assets (including PUMP-002 with zero readings to demonstrate insufficient-data guard)
    if db.query(Asset).count() == 0:
        demo_assets = [
            Asset(
                asset_id="CHILL-001",
                name="Primary Centrifugal Chiller 1",
                asset_type="Chiller",
                building_id=b2.id,
                location="Utility Basement Level B1",
                manufacturer="Trane",
                model="CVHF-1100",
                installation_date=date(2022, 4, 15),
                operational_status="Operational",
                last_maintenance_date=date(2026, 10, 12),
            ),
            Asset(
                asset_id="PUMP-001",
                name="Chilled Water Booster Pump A",
                asset_type="Water Pump",
                building_id=b2.id,
                location="Pump Room Bay 2",
                manufacturer="Grundfos",
                model="CRN-95-3",
                installation_date=date(2021, 8, 20),
                operational_status="Degraded",
                last_maintenance_date=date(2026, 7, 19),
            ),
            Asset(
                asset_id="GEN-001",
                name="Standby Diesel Generator 1",
                asset_type="Generator",
                building_id=b2.id,
                location="Exterior Generator Pad",
                manufacturer="Caterpillar",
                model="C18-600kW",
                installation_date=date(2020, 3, 10),
                operational_status="Degraded",
                last_maintenance_date=date(2026, 6, 4),
            ),
            Asset(
                asset_id="AHU-001",
                name="Main Atrium Air Handling Unit",
                asset_type="Air Handling Unit",
                building_id=b1.id,
                location="Mechanical Penthouse Floor 18",
                manufacturer="Carrier",
                model="39HQ-850",
                installation_date=date(2023, 1, 25),
                operational_status="Operational",
                last_maintenance_date=date(2026, 11, 2),
            ),
            Asset(
                asset_id="ELEV-001",
                name="High-Rise Traction Elevator E1",
                asset_type="Elevator",
                building_id=b1.id,
                location="Core Shaft A",
                manufacturer="Otis",
                model="Gen2-Regen",
                installation_date=date(2021, 11, 5),
                operational_status="Operational",
                last_maintenance_date=date(2026, 9, 14),
            ),
            Asset(
                asset_id="PUMP-002",
                name="Newly Commissioned Condenser Pump",
                asset_type="Water Pump",
                building_id=b2.id,
                location="Pump Room Bay 4",
                manufacturer="Grundfos",
                model="CRN-45-2",
                installation_date=date(2026, 12, 1),
                operational_status="Operational",
                last_maintenance_date=None,
            ),
        ]
        db.add_all(demo_assets)
        db.flush()

        # 4. Ingest synthetic demo telemetry for the first 5 assets
        now_utc = datetime.now(timezone.utc)
        df = generate_demo_readings(n_steps=20, step_minutes=15, seed=42, end_time=now_utc)
        for _, row in df.iterrows():
            vres = validate_and_classify_reading(
                db,
                asset_id=row["asset_id"],
                temperature=row["temperature"],
                vibration=row["vibration"],
                pressure=row["pressure"],
                power_draw=row["power_draw"],
                runtime_hours=row["runtime_hours"],
                timestamp_raw=row["timestamp"],
                now_utc=now_utc + timedelta(minutes=1),
            )
            if vres.is_valid and vres.parsed_timestamp is not None:
                db.add(
                    SensorReading(
                        asset_id=row["asset_id"],
                        temperature=float(row["temperature"]),
                        vibration=float(row["vibration"]),
                        pressure=float(row["pressure"]),
                        power_draw=float(row["power_draw"]),
                        runtime_hours=float(row["runtime_hours"]),
                        timestamp=vres.parsed_timestamp,
                        quality_status=vres.quality_status,
                        abnormal_flags=json.dumps(vres.abnormal_flags or []),
                        source="seed",
                    )
                )
        db.flush()

        # 5. Run health scoring, ML predictions, and alerts for all assets
        for asset in db.query(Asset).all():
            latest_r = (
                db.query(SensorReading)
                .filter(SensorReading.asset_id == asset.asset_id)
                .order_by(SensorReading.timestamp.desc())
                .first()
            )
            pred = run_asset_assessment(db, asset, now_utc=now_utc, persist_prediction=True)
            flags = json.loads(latest_r.abnormal_flags) if latest_r else []
            evaluate_and_trigger_alerts(
                db,
                asset=asset,
                reading=latest_r,
                prediction=pred,
                abnormal_flags=flags,
                now_utc=now_utc,
            )

        # 6. Seed 1 active Work Order and 1 historical Maintenance Record
        manager = users_by_email["manager@assetguard.demo"]
        tech = users_by_email["technician@assetguard.demo"]
        wo = WorkOrder(
            work_order_code="WO-2026-0001",
            asset_id="GEN-001",
            title="Inspect standby generator thermal & vibration spike",
            description="Elevated coolant temperature and bearing vibration detected by predictive risk model.",
            priority="Critical",
            status="Assigned",
            assigned_to_id=tech.id,
            created_by_id=manager.id,
        )
        db.add(wo)
        db.flush()

        db.add(
            MaintenanceRecord(
                asset_id="CHILL-001",
                work_order_id=None,
                performed_by_id=tech.id,
                maintenance_type="Preventive",
                summary="Quarterly condenser tube inspection and sensor calibration",
                inspection_notes="Approach temperature within spec; vibration baseline 1.1 mm/s.",
                repair_actions="Cleaned strainer basket and lubricated drive coupling.",
                performed_at=now_utc - timedelta(days=30),
            )
        )

    db.commit()
