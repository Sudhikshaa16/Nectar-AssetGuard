import csv
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, get_current_user, require_roles
from app.database import get_db
from app.models import Asset, QuarantinedReading, SensorReading, User
from app.schemas import (
    CsvRowError,
    CsvUploadReport,
    QuarantinedReadingOut,
    SensorIngestResponse,
    SensorReadingIn,
    SensorReadingOut,
)
from app.services.alert_service import evaluate_and_trigger_alerts
from app.services.ml_service import run_asset_assessment
from app.services.preprocessing import quarantine_reading, validate_and_classify_reading

router = APIRouter(prefix="/api/sensors", tags=["Sensor Ingestion"])


def _reading_to_out(r: SensorReading) -> SensorReadingOut:
    return SensorReadingOut(
        id=r.id,
        asset_id=r.asset_id,
        temperature=r.temperature,
        vibration=r.vibration,
        pressure=r.pressure,
        power_draw=r.power_draw,
        runtime_hours=r.runtime_hours,
        timestamp=r.timestamp,
        quality_status=r.quality_status,
        abnormal_flags=json.loads(r.abnormal_flags or "[]"),
        source=r.source,
        ingested_at=r.ingested_at,
    )


@router.get("/readings", response_model=list[SensorReadingOut])
def list_readings(
    asset_id: Optional[str] = Query(None),
    quality_status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(SensorReading)
    if asset_id:
        q = q.filter(SensorReading.asset_id == asset_id)
    if quality_status:
        q = q.filter(SensorReading.quality_status == quality_status)
    rows = q.order_by(SensorReading.timestamp.desc()).limit(limit).all()
    return [_reading_to_out(r) for r in rows]


@router.get("/quarantined", response_model=list[QuarantinedReadingOut])
def list_quarantined_readings(
    asset_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(QuarantinedReading)
    if asset_id:
        q = q.filter(QuarantinedReading.asset_id == asset_id)
    return q.order_by(QuarantinedReading.created_at.desc()).limit(limit).all()


@router.post("/readings", response_model=SensorIngestResponse, status_code=status.HTTP_201_CREATED)
def ingest_sensor_reading(
    payload: SensorReadingIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    asset_id = payload.asset_id.strip().upper()
    vres = validate_and_classify_reading(
        db,
        asset_id=asset_id,
        temperature=payload.temperature,
        vibration=payload.vibration,
        pressure=payload.pressure,
        power_draw=payload.power_draw,
        runtime_hours=payload.runtime_hours,
        timestamp_raw=payload.timestamp,
    )

    if not vres.is_valid:
        q_row = quarantine_reading(
            db,
            asset_id=asset_id,
            timestamp_raw=payload.timestamp,
            raw_payload=payload.model_dump(),
            validation_reason=vres.validation_reason or "Validation failed",
            source="api",
        )
        db.commit()
        status_code = status.HTTP_409_CONFLICT if vres.is_duplicate else status.HTTP_422_UNPROCESSABLE_ENTITY
        return JSONResponse(
            status_code=status_code,
            content={
                "status": "duplicate" if vres.is_duplicate else "quarantined",
                "detail": vres.validation_reason,
                "quarantined_id": q_row.id,
                "validation_reason": vres.validation_reason,
            },
        )

    reading = SensorReading(
        asset_id=asset_id,
        temperature=float(payload.temperature),
        vibration=float(payload.vibration),
        pressure=float(payload.pressure),
        power_draw=float(payload.power_draw),
        runtime_hours=float(payload.runtime_hours),
        timestamp=vres.parsed_timestamp,
        quality_status=vres.quality_status,
        abnormal_flags=json.dumps(vres.abnormal_flags or []),
        source="api",
    )
    db.add(reading)
    db.flush()

    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    prediction = run_asset_assessment(db, asset, persist_prediction=True)
    alerts = evaluate_and_trigger_alerts(
        db,
        asset=asset,
        reading=reading,
        prediction=prediction,
        abnormal_flags=vres.abnormal_flags or [],
    )
    db.commit()
    db.refresh(reading)
    db.refresh(asset)

    return SensorIngestResponse(
        status="accepted",
        reading=_reading_to_out(reading),
        health_score=asset.current_health_score,
        health_band=asset.health_band,
        prediction_summary={
            "id": prediction.id,
            "status": prediction.status,
            "prediction_result": prediction.prediction_result,
            "failure_probability": prediction.failure_probability,
            "rul_hours": prediction.rul_hours,
            "status_message": prediction.status_message,
        },
        alerts_triggered=alerts,
    )


@router.post("/upload-csv", response_model=CsvUploadReport)
async def upload_sensor_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are supported.")

    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded.")

    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"asset_id", "temperature", "vibration", "pressure", "power_draw", "runtime_hours", "timestamp"}
    if not reader.fieldnames or not required_cols.issubset({c.strip() for c in reader.fieldnames}):
        raise HTTPException(
            status_code=400,
            detail=f"CSV must contain required columns: {', '.join(sorted(required_cols))}.",
        )

    total_rows = 0
    accepted_count = 0
    rejected_count = 0
    duplicate_count = 0
    accepted_assets: set[str] = set()
    rejected_records: list[CsvRowError] = []

    for idx, raw_row in enumerate(reader, start=2):  # Header is line 1
        total_rows += 1
        row = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in raw_row.items() if k is not None}
        asset_id = (row.get("asset_id") or "").upper()
        ts_raw = row.get("timestamp") or ""

        vres = validate_and_classify_reading(
            db,
            asset_id=asset_id,
            temperature=row.get("temperature"),
            vibration=row.get("vibration"),
            pressure=row.get("pressure"),
            power_draw=row.get("power_draw"),
            runtime_hours=row.get("runtime_hours"),
            timestamp_raw=ts_raw,
        )

        if not vres.is_valid:
            if vres.is_duplicate:
                duplicate_count += 1
            else:
                rejected_count += 1
            quarantine_reading(
                db,
                asset_id=asset_id or None,
                timestamp_raw=ts_raw,
                raw_payload=row,
                validation_reason=vres.validation_reason or "Invalid CSV row",
                source="csv",
            )
            rejected_records.append(
                CsvRowError(
                    row_number=idx,
                    asset_id=asset_id or None,
                    reason=vres.validation_reason or "Validation failed",
                    raw_row=row,
                )
            )
            continue

        reading = SensorReading(
            asset_id=asset_id,
            temperature=float(row["temperature"]),
            vibration=float(row["vibration"]),
            pressure=float(row["pressure"]),
            power_draw=float(row["power_draw"]),
            runtime_hours=float(row["runtime_hours"]),
            timestamp=vres.parsed_timestamp,
            quality_status=vres.quality_status,
            abnormal_flags=json.dumps(vres.abnormal_flags or []),
            source="csv",
        )
        db.add(reading)
        db.flush()
        accepted_count += 1
        accepted_assets.add(asset_id)

    # Re-evaluate health, ML prediction, and alerts once per affected asset
    for aid in sorted(accepted_assets):
        asset = db.query(Asset).filter(Asset.asset_id == aid).first()
        if asset:
            latest_r = (
                db.query(SensorReading)
                .filter(SensorReading.asset_id == aid)
                .order_by(SensorReading.timestamp.desc())
                .first()
            )
            pred = run_asset_assessment(db, asset, persist_prediction=True)
            flags = json.loads(latest_r.abnormal_flags or "[]") if latest_r else []
            evaluate_and_trigger_alerts(
                db,
                asset=asset,
                reading=latest_r,
                prediction=pred,
                abnormal_flags=flags,
            )

    db.commit()

    return CsvUploadReport(
        total_rows=total_rows,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        duplicate_count=duplicate_count,
        accepted_asset_ids=sorted(accepted_assets),
        rejected_records=rejected_records,
    )
