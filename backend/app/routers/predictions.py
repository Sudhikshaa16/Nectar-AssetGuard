import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_MANAGER, get_current_user, require_roles
from app.database import get_db
from app.models import Asset, MaintenanceRecord, Prediction, SensorReading, User
from app.schemas import LlmRecommendationOut, PredictionOut
from app.services.alert_service import evaluate_and_trigger_alerts
from app.services.llm_service import generate_maintenance_recommendation
from app.services.ml_service import model_registry, run_asset_assessment

router = APIRouter(prefix="/api/predictions", tags=["Predictions & Explainability"])


def _to_prediction_out(p: Prediction) -> PredictionOut:
    return PredictionOut(
        id=p.id,
        asset_id=p.asset_id,
        prediction_timestamp=p.prediction_timestamp,
        latest_reading_timestamp=p.latest_reading_timestamp,
        failure_probability=p.failure_probability,
        prediction_horizon_hours=p.prediction_horizon_hours,
        model_version=p.model_version,
        prediction_result=p.prediction_result,
        status=p.status,
        status_message=p.status_message,
        is_probability_estimate=p.is_probability_estimate,
        rul_hours=p.rul_hours,
        rul_lower_hours=p.rul_lower_hours,
        rul_upper_hours=p.rul_upper_hours,
        rul_method=p.rul_method,
        rul_uncertainty_note=p.rul_uncertainty_note,
        health_score=p.health_score,
        health_band=p.health_band,
        explanation=json.loads(p.explanation_json or "{}"),
    )


@router.get("/model-info")
def get_model_info(_: User = Depends(get_current_user)):
    model_registry.ensure_loaded()
    return {
        "evaluation_report": model_registry.evaluation_report,
        "eda_summary": model_registry.eda_summary,
    }


@router.get("", response_model=list[PredictionOut])
def list_predictions(
    asset_id: Optional[str] = Query(None),
    latest_only: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if latest_only and not asset_id:
        assets = db.query(Asset).filter(Asset.is_archived.is_(False)).all()
        results: list[PredictionOut] = []
        for asset in assets:
            latest = (
                db.query(Prediction)
                .filter(Prediction.asset_id == asset.asset_id)
                .order_by(Prediction.id.desc())
                .first()
            )
            if latest:
                results.append(_to_prediction_out(latest))
        return results

    q = db.query(Prediction)
    if asset_id:
        q = q.filter(Prediction.asset_id == asset_id)
    rows = q.order_by(Prediction.id.desc()).limit(limit).all()
    return [_to_prediction_out(p) for p in rows]


@router.post("/run/{asset_id}", response_model=PredictionOut)
def run_prediction_for_asset(
    asset_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(ROLE_ADMIN, ROLE_MANAGER)),
):
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")

    latest_r = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset_id)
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
    db.refresh(pred)
    return _to_prediction_out(pred)


@router.get("/{asset_id}/recommendation", response_model=LlmRecommendationOut)
def get_asset_llm_recommendation(
    asset_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    asset = db.query(Asset).filter(Asset.asset_id == asset_id).first()
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_id}' not found.")

    latest_pred = (
        db.query(Prediction)
        .filter(Prediction.asset_id == asset_id)
        .order_by(Prediction.id.desc())
        .first()
    )
    if latest_pred is None:
        latest_pred = run_asset_assessment(db, asset, persist_prediction=True)
        db.commit()
        db.refresh(latest_pred)

    recent_maint = (
        db.query(MaintenanceRecord)
        .filter(MaintenanceRecord.asset_id == asset_id)
        .order_by(MaintenanceRecord.performed_at.desc())
        .limit(5)
        .all()
    )
    rec = generate_maintenance_recommendation(
        asset=asset,
        prediction=latest_pred,
        recent_maintenance=recent_maint,
    )
    return LlmRecommendationOut(**rec)
