"""
Online ML Inference, RUL Estimation, and SHAP Explainability Service.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
from sqlalchemy.orm import Session

from app.config import settings
from app.ml.features import FEATURE_COLUMNS, FEATURE_DISPLAY_NAMES, engineer_features_for_asset_df
from app.ml.train import MODEL_VERSION, train_and_evaluate
from app.models import Asset, Prediction, SensorReading
from app.services.health_score import compute_health_score
from app.services.preprocessing import check_staleness, ensure_utc
from app.services.thresholds import get_effective_thresholds, get_system_config


class ModelRegistry:
    def __init__(self) -> None:
        self.clf = None
        self.rul_reg = None
        self.explainer = None
        self.evaluation_report: dict[str, Any] = {}
        self.eda_summary: dict[str, Any] = {}
        self._loaded = False

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        art_dir = Path(settings.MODEL_ARTIFACTS_DIR)
        clf_path = art_dir / "failure_classifier.joblib"
        rul_path = art_dir / "rul_regressor.joblib"
        report_path = art_dir / "evaluation_report.json"
        eda_path = art_dir / "eda_summary.json"

        if not clf_path.exists() or not rul_path.exists():
            train_and_evaluate()

        self.clf = joblib.load(clf_path)
        self.rul_reg = joblib.load(rul_path)
        try:
            self.explainer = shap.TreeExplainer(self.clf)
        except Exception:
            self.explainer = None

        if report_path.exists():
            self.evaluation_report = json.loads(report_path.read_text(encoding="utf-8"))
        if eda_path.exists():
            self.eda_summary = json.loads(eda_path.read_text(encoding="utf-8"))
        self._loaded = True


model_registry = ModelRegistry()


def _normal_range_for_feature(feature: str, thresholds: dict[str, dict]) -> str:
    if feature.startswith("temp"):
        c = thresholds["temperature"]
        return f"{c['normal_min']} - {c['normal_max']} {c['unit']}"
    if feature.startswith("vib"):
        c = thresholds["vibration"]
        return f"{c['normal_min']} - {c['normal_max']} {c['unit']}"
    if feature.startswith("pres"):
        c = thresholds["pressure"]
        return f"{c['normal_min']} - {c['normal_max']} {c['unit']}"
    if feature.startswith("power"):
        c = thresholds["power_draw"]
        return f"{c['normal_min']} - {c['normal_max']} {c['unit']}"
    if feature == "runtime_hours":
        c = thresholds["runtime_hours"]
        return f"<= {c['normal_max']} {c['unit']}"
    return "Asset profile baseline"


def _compute_local_explanation(
    X_row: pd.DataFrame,
    thresholds: dict[str, dict],
) -> tuple[list[dict[str, Any]], str]:
    """
    Compute individual-prediction SHAP contributions (never global importances).
    Falls back to local mean-baseline perturbation if TreeExplainer is unavailable.
    """
    method = "SHAP TreeExplainer (individual prediction)"
    shap_vec: np.ndarray | None = None

    if model_registry.explainer is not None:
        try:
            raw_shap = model_registry.explainer.shap_values(X_row)
            if isinstance(raw_shap, list):
                # Class 1 (failure) values
                shap_vec = np.asarray(raw_shap[1][0], dtype=float)
            else:
                arr = np.asarray(raw_shap, dtype=float)
                if arr.ndim == 3:
                    shap_vec = arr[0, :, 1]
                elif arr.ndim == 2:
                    shap_vec = arr[0]
        except Exception:
            shap_vec = None

    if shap_vec is None:
        method = "Local Baseline Perturbation (SHAP fallback)"
        base_prob = float(model_registry.clf.predict_proba(X_row)[0][1])
        shap_vec = np.zeros(len(FEATURE_COLUMNS), dtype=float)
        for idx, col in enumerate(FEATURE_COLUMNS):
            if col.startswith("type_") or col == "reading_count":
                continue
            perturbed = X_row.copy()
            if col.endswith("_dev_ratio") or col.endswith("_roc"):
                perturbed[col] = 0.0
            elif col in ("temperature", "temp_roll_mean", "temp_roll_max"):
                c = thresholds["temperature"]
                perturbed[col] = (c["normal_min"] + c["normal_max"]) / 2.0
            elif col in ("vibration", "vib_roll_mean", "vib_roll_max"):
                c = thresholds["vibration"]
                perturbed[col] = (c["normal_min"] + c["normal_max"]) / 2.0
            elif col in ("pressure", "pres_roll_mean", "pres_roll_max"):
                c = thresholds["pressure"]
                perturbed[col] = (c["normal_min"] + c["normal_max"]) / 2.0
            elif col in ("power_draw", "power_roll_mean", "power_roll_max"):
                c = thresholds["power_draw"]
                perturbed[col] = (c["normal_min"] + c["normal_max"]) / 2.0
            new_prob = float(model_registry.clf.predict_proba(perturbed)[0][1])
            shap_vec[idx] = base_prob - new_prob

    contributions: list[dict[str, Any]] = []
    for idx, col in enumerate(FEATURE_COLUMNS):
        if col.startswith("type_"):
            continue
        val = float(X_row.iloc[0][col])
        contrib = float(shap_vec[idx])
        direction = (
            "increases_risk"
            if contrib > 0.005
            else ("decreases_risk" if contrib < -0.005 else "neutral")
        )
        contributions.append(
            {
                "feature": col,
                "display_name": FEATURE_DISPLAY_NAMES.get(col, col),
                "current_value": round(val, 3),
                "normal_range": _normal_range_for_feature(col, thresholds),
                "contribution": round(contrib, 4),
                "direction": direction,
            }
        )

    contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    return contributions[:8], method


def run_asset_assessment(
    db: Session,
    asset: Asset,
    *,
    now_utc: datetime | None = None,
    persist_prediction: bool = True,
) -> Prediction:
    """
    Evaluate health score, staleness, minimum history, ML failure probability, RUL, and SHAP explanation.
    """
    now = now_utc or datetime.now(timezone.utc)
    model_registry.ensure_loaded()
    sys_cfg = get_system_config(db)
    horizon_hours = int(sys_cfg["prediction_horizon_hours"])
    high_risk_cutoff = float(sys_cfg["high_risk_threshold"])

    readings = (
        db.query(SensorReading)
        .filter(SensorReading.asset_id == asset.asset_id)
        .order_by(SensorReading.timestamp.asc())
        .all()
    )

    latest = readings[-1] if readings else None
    staleness = check_staleness(db, latest, now_utc=now)
    health_res = compute_health_score(db, asset, readings)

    if health_res is not None:
        if (
            asset.current_health_score is None
            or abs(asset.current_health_score - health_res.score) >= 0.05
            or asset.health_band != health_res.band
        ):
            asset.previous_health_score = health_res.previous_score
            asset.current_health_score = health_res.score
            asset.health_band = health_res.band
            asset.health_trend = health_res.trend
    else:
        asset.health_band = "Insufficient Data"
        asset.health_trend = "Unknown"

    # Guard 1: Insufficient history (e.g., brand-new asset with < MIN_HISTORY_READINGS)
    if len(readings) < settings.MIN_HISTORY_READINGS:
        pred = Prediction(
            asset_id=asset.asset_id,
            prediction_timestamp=now,
            latest_reading_timestamp=ensure_utc(latest.timestamp) if latest else None,
            failure_probability=None,
            prediction_horizon_hours=horizon_hours,
            model_version=MODEL_VERSION,
            prediction_result="Insufficient Data",
            status="insufficient_data",
            status_message=(
                f"Only {len(readings)} valid sensor reading(s) available. At least {settings.MIN_HISTORY_READINGS} "
                "readings are required before generating ML failure predictions or RUL estimates."
            ),
            is_probability_estimate=True,
            rul_hours=None,
            rul_lower_hours=None,
            rul_upper_hours=None,
            rul_method="Not computed (insufficient history)",
            rul_uncertainty_note="Requires at least 3 valid sequential readings.",
            health_score=health_res.score if health_res else None,
            health_band=health_res.band if health_res else "Insufficient Data",
            explanation_json=json.dumps(
                {
                    "status": "insufficient_data",
                    "readings_count": len(readings),
                    "required_readings": settings.MIN_HISTORY_READINGS,
                    "top_contributors": [],
                    "abnormalities": health_res.abnormalities if health_res else [],
                }
            ),
        )
        if persist_prediction:
            db.add(pred)
            db.flush()
        return pred

    # Guard 2: Stale sensor data — do not treat old readings as current!
    if staleness["is_stale"]:
        pred = Prediction(
            asset_id=asset.asset_id,
            prediction_timestamp=now,
            latest_reading_timestamp=ensure_utc(latest.timestamp) if latest else None,
            failure_probability=None,
            prediction_horizon_hours=horizon_hours,
            model_version=MODEL_VERSION,
            prediction_result="Stale Data",
            status="stale_data",
            status_message=staleness["message"],
            is_probability_estimate=True,
            rul_hours=None,
            rul_lower_hours=None,
            rul_upper_hours=None,
            rul_method="Suspended due to stale telemetry",
            rul_uncertainty_note="RUL and failure risk suspended until current sensor readings arrive.",
            health_score=health_res.score if health_res else None,
            health_band=health_res.band if health_res else None,
            explanation_json=json.dumps(
                {
                    "status": "stale_data",
                    "staleness": {
                        "minutes_since_last_reading": staleness["minutes_since_last_reading"],
                        "stale_interval_minutes": staleness["stale_interval_minutes"],
                    },
                    "top_contributors": [],
                    "abnormalities": health_res.abnormalities if health_res else [],
                }
            ),
        )
        if persist_prediction:
            db.add(pred)
            db.flush()
        return pred

    # Valid & current history -> Run engineered features + RF Classifier + RF Regressor + SHAP
    thresholds = get_effective_thresholds(db, asset.asset_type, asset.asset_id)
    df = pd.DataFrame(
        [
            {
                "temperature": r.temperature,
                "vibration": r.vibration,
                "pressure": r.pressure,
                "power_draw": r.power_draw,
                "runtime_hours": r.runtime_hours,
                "timestamp": ensure_utc(r.timestamp),
            }
            for r in readings[-30:]
        ]
    )
    feat_df = engineer_features_for_asset_df(df, asset_type=asset.asset_type, thresholds_override=thresholds, window=5)
    X_latest = feat_df[FEATURE_COLUMNS].iloc[[-1]].astype(float)

    failure_prob = float(model_registry.clf.predict_proba(X_latest)[0][1])
    failure_prob = round(max(0.0, min(1.0, failure_prob)), 4)

    if failure_prob >= high_risk_cutoff:
        result_label = "High Risk"
    elif failure_prob >= 0.35:
        result_label = "Moderate Risk"
    else:
        result_label = "Low Risk"

    # RUL via RandomForestRegressor ensemble mean & tree spread for uncertainty bounds
    tree_preds = np.array([float(est.predict(X_latest.values)[0]) for est in model_registry.rul_reg.estimators_])
    rul_mean = float(np.mean(tree_preds))
    rul_std = float(np.std(tree_preds))
    rul_lower = round(max(0.0, rul_mean - 1.28 * rul_std), 1)
    rul_upper = round(min(300.0, rul_mean + 1.28 * rul_std), 1)
    rul_est = round(max(0.0, rul_mean), 1)

    top_contributors, explain_method = _compute_local_explanation(X_latest, thresholds)

    explanation_payload = {
        "status": "ok",
        "explanation_method": explain_method,
        "disclaimer": (
            "Failure probability and SHAP explanations are model estimates based on synthetic degradation patterns; "
            "they highlight contributing telemetry signals rather than proving a specific mechanical defect."
        ),
        "current_sensors": {
            "temperature": round(float(latest.temperature), 2),
            "vibration": round(float(latest.vibration), 2),
            "pressure": round(float(latest.pressure), 2),
            "power_draw": round(float(latest.power_draw), 2),
            "runtime_hours": round(float(latest.runtime_hours), 2),
        },
        "normal_ranges": {
            p: f"{thresholds[p]['normal_min']} - {thresholds[p]['normal_max']} {thresholds[p]['unit']}"
            for p in ("temperature", "vibration", "pressure", "power_draw")
        },
        "top_contributors": top_contributors,
        "abnormalities": health_res.abnormalities if health_res else [],
        "component_health_scores": health_res.component_scores if health_res else {},
    }

    pred = Prediction(
        asset_id=asset.asset_id,
        prediction_timestamp=now,
        latest_reading_timestamp=ensure_utc(latest.timestamp),
        failure_probability=failure_prob,
        prediction_horizon_hours=horizon_hours,
        model_version=MODEL_VERSION,
        prediction_result=result_label,
        status="ok",
        status_message="Prediction generated from current valid sensor telemetry.",
        is_probability_estimate=True,
        rul_hours=rul_est,
        rul_lower_hours=rul_lower,
        rul_upper_hours=rul_upper,
        rul_method="RandomForestRegressor (trained on synthetic degradation histories)",
        rul_uncertainty_note=(
            f"80% tree-ensemble interval: {rul_lower}–{rul_upper} operating hours "
            "(synthetic degradation model estimate, capped at 300 hrs)."
        ),
        health_score=health_res.score if health_res else None,
        health_band=health_res.band if health_res else None,
        explanation_json=json.dumps(explanation_payload),
    )
    if persist_prediction:
        db.add(pred)
        db.flush()
    return pred
