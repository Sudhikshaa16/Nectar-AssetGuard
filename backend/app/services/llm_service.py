"""
Gemini LLM Maintenance Recommendation Service with Deterministic Rule-Based Fallback.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import settings
from app.models import Asset, MaintenanceRecord, Prediction


DISCLAIMER_TEXT = (
    "Recommendations are advisory maintenance guidance based on sensor telemetry and statistical model estimates. "
    "Verify physical equipment conditions on-site before performing repairs."
)


def _build_fallback_recommendation(
    *,
    asset: Asset,
    prediction: Prediction | None,
    explanation: dict[str, Any],
    recent_maintenance: list[MaintenanceRecord],
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    health_score = asset.current_health_score
    health_band = asset.health_band or "Unknown"
    prob = prediction.failure_probability if prediction else None
    rul = prediction.rul_hours if prediction else None
    horizon = prediction.prediction_horizon_hours if prediction else settings.PREDICTION_HORIZON_HOURS
    abnormalities = explanation.get("abnormalities", [])
    contributors = explanation.get("top_contributors", [])

    abnormal_lines: list[str] = []
    for ab in abnormalities:
        abnormal_lines.append(
            f"{ab['parameter'].replace('_', ' ').title()}: {ab['value']} {ab['unit']} "
            f"(normal {ab['normal_range']}, severity: {ab['severity']})"
        )
    if not abnormal_lines:
        for c in contributors[:3]:
            if c.get("direction") == "increases_risk":
                abnormal_lines.append(
                    f"{c['display_name']}: {c['current_value']} (baseline {c['normal_range']}, risk contribution +{c['contribution']})"
                )
    if not abnormal_lines:
        abnormal_lines.append("No major sensor threshold breaches detected in latest valid telemetry.")

    # Priority logic
    if prediction and prediction.status == "stale_data":
        priority = "Medium"
        summary = (
            f"Telemetry for {asset.name} ({asset.asset_id}, {asset.asset_type}) is stale. "
            "Current failure risk cannot be reliably evaluated until sensor connectivity is restored."
        )
        steps = [
            "Inspect field sensor gateway, PLC polling interval, and network telemetry feed.",
            "Confirm local equipment gauges match last known operating state.",
            "Upload or verify fresh readings before clearing monitoring alerts.",
        ]
        next_action = "Assign technician or controls engineer to restore live sensor telemetry."
    elif prediction and prediction.status == "insufficient_data":
        priority = "Low"
        summary = (
            f"{asset.name} ({asset.asset_id}) has insufficient historical readings for ML failure prediction. "
            "Continue collecting baseline telemetry."
        )
        steps = [
            f"Verify at least {settings.MIN_HISTORY_READINGS} sequential readings are ingested.",
            "Confirm sensor calibration against nameplate operating parameters.",
        ]
        next_action = "Continue automated telemetry collection and re-evaluate once baseline history accumulates."
    else:
        prob_str = f"{round(prob * 100, 1)}%" if prob is not None else "N/A"
        rul_str = f"{rul} operating hours" if rul is not None else "N/A"
        score_str = f"{health_score}/100 ({health_band})" if health_score is not None else "N/A"

        if health_band == "Critical" or (prob is not None and prob >= 0.75):
            priority = "Critical"
            next_action = f"Dispatch a technician immediately to inspect {asset.asset_id} and initiate preventive shutdown/isolation if unsafe."
        elif health_band == "Watch" or (prob is not None and prob >= 0.4):
            priority = "High"
            next_action = f"Schedule targeted inspection within {max(4, min(24, int(rul or 24)))} hours and prepare spare parts."
        else:
            priority = "Low"
            next_action = "Continue routine condition monitoring and scheduled preventive maintenance."

        summary = (
            f"{asset.name} ({asset.asset_id}, {asset.asset_type}) has a current health score of {score_str}, "
            f"estimated {horizon}h failure risk of {prob_str}, and estimated RUL of {rul_str}."
        )

        steps = _asset_specific_inspection_steps(asset.asset_type, abnormalities)
        if recent_maintenance:
            last_m = recent_maintenance[0]
            steps.append(
                f"Review prior maintenance ({last_m.performed_at.date().isoformat()}): {last_m.summary}."
            )

    return {
        "asset_id": asset.asset_id,
        "source": "deterministic_fallback",
        "is_fallback": True,
        "generated_at": now,
        "summary_of_condition": summary,
        "contributing_abnormal_readings": abnormal_lines,
        "recommended_inspection_steps": steps,
        "suggested_maintenance_priority": priority,
        "suggested_next_action": next_action,
        "disclaimer": f"[Rule-Based Fallback Recommendation] {DISCLAIMER_TEXT}",
    }


def _asset_specific_inspection_steps(asset_type: str, abnormalities: list[dict[str, Any]]) -> list[str]:
    ab_params = {ab.get("parameter") for ab in abnormalities}
    steps: list[str] = []
    if asset_type == "Chiller":
        steps.append("Check evaporator/condenser approach temperatures, refrigerant charge, and cooling water flow.")
        steps.append("Inspect compressor bearings and motor amp draw for mechanical drag or fouling.")
    elif asset_type == "Water Pump":
        steps.append("Inspect mechanical seal, shaft alignment, and bearing housing temperature/vibration.")
        steps.append("Check suction strainer, cavitation signs, and discharge valve pressure drop.")
    elif asset_type == "Generator":
        steps.append("Inspect coolant loop, radiator airflow, lube oil pressure, and exhaust temperature.")
        steps.append("Verify alternator mounts, belt tension, and load bank balance.")
    elif asset_type == "Air Handling Unit":
        steps.append("Inspect supply fan bearings, belt alignment, and damper actuator positions.")
        steps.append("Check filter differential pressure and coil cleanliness.")
    else:  # Elevator
        steps.append("Inspect traction sheave, hoist motor temperature, brake clearance, and guide rail lubrication.")
        steps.append("Review drive inverter current harmonics and car ride vibration.")

    if "vibration" in ab_params:
        steps.append("Perform handheld vibration check to verify alignment, imbalance, or bearing wear.")
    if "temperature" in ab_params:
        steps.append("Verify cooling airflow/lubrication and confirm thermal sensor calibration with IR thermometer.")
    return steps


def generate_maintenance_recommendation(
    *,
    asset: Asset,
    prediction: Prediction | None,
    recent_maintenance: list[MaintenanceRecord],
) -> dict[str, Any]:
    """Generate structured maintenance recommendations via Gemini API or deterministic fallback."""
    explanation = {}
    if prediction and prediction.explanation_json:
        try:
            explanation = json.loads(prediction.explanation_json)
        except Exception:
            explanation = {}

    if not settings.GEMINI_API_KEY.strip():
        return _build_fallback_recommendation(
            asset=asset,
            prediction=prediction,
            explanation=explanation,
            recent_maintenance=recent_maintenance,
        )

    context_payload = {
        "asset_id": asset.asset_id,
        "asset_type": asset.asset_type,
        "operational_status": asset.operational_status,
        "current_health_score": asset.current_health_score,
        "health_band": asset.health_band,
        "prediction_status": prediction.status if prediction else "none",
        "failure_probability_estimate": prediction.failure_probability if prediction else None,
        "prediction_horizon_hours": prediction.prediction_horizon_hours if prediction else settings.PREDICTION_HORIZON_HOURS,
        "rul_hours_estimate": prediction.rul_hours if prediction else None,
        "sensor_values": explanation.get("current_sensors", {}),
        "normal_ranges": explanation.get("normal_ranges", {}),
        "top_prediction_contributors": explanation.get("top_contributors", [])[:5],
        "recent_maintenance_history": [
            {
                "date": m.performed_at.isoformat(),
                "type": m.maintenance_type,
                "summary": m.summary,
                "repair_actions": m.repair_actions,
            }
            for m in recent_maintenance[:3]
        ],
    }

    prompt = (
        "You are an industrial predictive maintenance advisor. Based ONLY on the verified JSON telemetry below, "
        "return a strict JSON object with keys: "
        "summary_of_condition (string), "
        "contributing_abnormal_readings (array of strings), "
        "recommended_inspection_steps (array of 3-5 concise actionable strings), "
        "suggested_maintenance_priority (one of Critical, High, Medium, Low), "
        "suggested_next_action (string). "
        "Rules: Do NOT invent sensor numbers, do NOT claim unverified mechanical diagnoses as proven fact, "
        "and do NOT imply automated execution.\n\n"
        f"TELEMETRY CONTEXT:\n{json.dumps(context_payload, indent=2)}"
    )

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
    )

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
                },
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            return {
                "asset_id": asset.asset_id,
                "source": "gemini",
                "is_fallback": False,
                "generated_at": datetime.now(timezone.utc),
                "summary_of_condition": str(parsed["summary_of_condition"]),
                "contributing_abnormal_readings": [str(x) for x in parsed.get("contributing_abnormal_readings", [])],
                "recommended_inspection_steps": [str(x) for x in parsed.get("recommended_inspection_steps", [])],
                "suggested_maintenance_priority": str(parsed.get("suggested_maintenance_priority", "Medium")),
                "suggested_next_action": str(parsed["suggested_next_action"]),
                "disclaimer": DISCLAIMER_TEXT,
            }
    except Exception:
        return _build_fallback_recommendation(
            asset=asset,
            prediction=prediction,
            explanation=explanation,
            recent_maintenance=recent_maintenance,
        )
