from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Alert, Asset, MaintenanceRecord, Prediction, SensorReading, User, WorkOrder

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    trend_asset_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    assets = db.query(Asset).filter(Asset.is_archived.is_(False)).all()
    total_assets = len(assets)
    good_assets = sum(1 for a in assets if a.health_band == "Good")
    watch_assets = sum(1 for a in assets if a.health_band == "Watch")
    critical_assets = sum(1 for a in assets if a.health_band == "Critical")
    insufficient_assets = sum(1 for a in assets if a.health_band in (None, "Insufficient Data"))

    scored = [a.current_health_score for a in assets if a.current_health_score is not None]
    avg_health = round(sum(scored) / len(scored), 1) if scored else None

    latest_preds: list[Prediction] = []
    for a in assets:
        p = (
            db.query(Prediction)
            .filter(Prediction.asset_id == a.asset_id)
            .order_by(Prediction.id.desc())
            .first()
        )
        if p:
            latest_preds.append(p)

    high_risk_preds = [
        p for p in latest_preds if p.status == "ok" and (p.failure_probability or 0.0) >= 0.65
    ]

    upcoming_failures = sorted(
        [
            {
                "asset_id": p.asset_id,
                "asset_name": next((a.name for a in assets if a.asset_id == p.asset_id), p.asset_id),
                "asset_type": next((a.asset_type for a in assets if a.asset_id == p.asset_id), ""),
                "failure_probability": p.failure_probability,
                "prediction_horizon_hours": p.prediction_horizon_hours,
                "prediction_result": p.prediction_result,
                "rul_hours": p.rul_hours,
                "health_score": p.health_score,
                "health_band": p.health_band,
            }
            for p in latest_preds
            if p.status == "ok" and (p.failure_probability or 0.0) >= 0.35
        ],
        key=lambda x: x["failure_probability"] or 0.0,
        reverse=True,
    )

    active_alerts = (
        db.query(Alert)
        .filter(Alert.status.in_(["Open", "Acknowledged", "Reopened"]))
        .count()
    )
    open_work_orders = (
        db.query(WorkOrder)
        .filter(WorkOrder.status.in_(["Open", "Assigned", "In Progress"]))
        .count()
    )

    # Trend chart asset: requested asset, or highest-risk asset, or first asset with readings
    selected_asset_id = trend_asset_id
    if not selected_asset_id and upcoming_failures:
        selected_asset_id = upcoming_failures[0]["asset_id"]
    if not selected_asset_id and assets:
        selected_asset_id = assets[0].asset_id

    trend_series = []
    if selected_asset_id:
        readings = (
            db.query(SensorReading)
            .filter(SensorReading.asset_id == selected_asset_id)
            .order_by(SensorReading.timestamp.desc())
            .limit(20)
            .all()
        )
        trend_series = [
            {
                "timestamp": r.timestamp.isoformat(),
                "temperature": r.temperature,
                "vibration": r.vibration,
                "pressure": r.pressure,
                "power_draw": r.power_draw,
            }
            for r in reversed(readings)
        ]

    recent_maint = (
        db.query(MaintenanceRecord)
        .order_by(MaintenanceRecord.performed_at.desc())
        .limit(6)
        .all()
    )

    return {
        "kpis": {
            "total_assets": total_assets,
            "good_assets": good_assets,
            "watch_assets": watch_assets,
            "critical_assets": critical_assets,
            "insufficient_data_assets": insufficient_assets,
            "average_health_score": avg_health,
            "high_risk_predictions": len(high_risk_preds),
            "active_alerts": active_alerts,
            "open_work_orders": open_work_orders,
        },
        "health_distribution": [
            {"band": "Good", "count": good_assets, "color": "#16a34a"},
            {"band": "Watch", "count": watch_assets, "color": "#d97706"},
            {"band": "Critical", "count": critical_assets, "color": "#dc2626"},
            {"band": "Insufficient Data", "count": insufficient_assets, "color": "#64748b"},
        ],
        "upcoming_predicted_failures": upcoming_failures,
        "trend_asset_id": selected_asset_id,
        "sensor_trend": trend_series,
        "recent_maintenance_activities": [
            {
                "id": m.id,
                "asset_id": m.asset_id,
                "asset_name": m.asset.name if m.asset else m.asset_id,
                "maintenance_type": m.maintenance_type,
                "summary": m.summary,
                "performed_by_name": m.performed_by.full_name if m.performed_by else None,
                "performed_at": m.performed_at,
            }
            for m in recent_maint
        ],
    }
