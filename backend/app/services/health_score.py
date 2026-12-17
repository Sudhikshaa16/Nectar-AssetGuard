"""Independent sensor-based asset health scoring (0-100)."""
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.models import Asset, SensorReading
from app.services.preprocessing import ensure_utc
from app.services.thresholds import get_effective_thresholds, get_system_config


@dataclass
class HealthScoreResult:
    score: float
    previous_score: float | None
    band: str
    trend: str
    abnormalities: list[dict[str, Any]]
    component_scores: dict[str, float]


def _parameter_health_score(value: float, cfg: dict) -> tuple[float, str]:
    """
    Score a single sensor parameter on 0-100 scale based on normal/warning/critical bounds:
    - Within [normal_min, normal_max]: 85 to 100 (100 at midpoint, smoothly down to 85 at edges)
    - Between normal and warning: 55 to 84
    - Between warning and critical: 20 to 54
    - Beyond critical: 0 to 19
    """
    n_min = float(cfg["normal_min"])
    n_max = float(cfg["normal_max"])
    w_max = float(cfg["warning_max"])
    c_max = float(cfg["critical_max"])
    w_min = cfg.get("warning_min")
    c_min = cfg.get("critical_min")

    if n_min <= value <= n_max:
        mid = (n_min + n_max) / 2.0
        half_span = max((n_max - n_min) / 2.0, 1e-6)
        dist_ratio = abs(value - mid) / half_span
        return round(100.0 - 12.0 * dist_ratio, 2), "Normal"

    # Upper side breach
    if value > n_max:
        if value <= w_max:
            ratio = (value - n_max) / max(w_max - n_max, 1e-6)
            return round(85.0 - 30.0 * ratio, 2), "Warning"
        if value <= c_max:
            ratio = (value - w_max) / max(c_max - w_max, 1e-6)
            return round(55.0 - 35.0 * ratio, 2), "Elevated"
        excess = min(1.0, (value - c_max) / max(c_max - w_max, 1e-6))
        return round(max(0.0, 20.0 - 20.0 * excess), 2), "Critical"

    # Lower side breach
    if w_min is not None and value >= float(w_min):
        ratio = (n_min - value) / max(n_min - float(w_min), 1e-6)
        return round(85.0 - 30.0 * ratio, 2), "Warning"
    if c_min is not None and value >= float(c_min):
        ref_w = float(w_min) if w_min is not None else n_min
        ratio = (ref_w - value) / max(ref_w - float(c_min), 1e-6)
        return round(55.0 - 35.0 * ratio, 2), "Elevated"
    if c_min is not None:
        excess = min(1.0, (float(c_min) - value) / max(n_min - float(c_min), 1e-6))
        return round(max(0.0, 20.0 - 20.0 * excess), 2), "Critical"

    # Below normal_min when no lower warning/critical configured -> mild penalty
    ratio = min(1.0, (n_min - value) / max(abs(n_min), 10.0))
    return round(max(40.0, 85.0 - 35.0 * ratio), 2), "Warning"


def compute_health_score(
    db: Session,
    asset: Asset,
    recent_readings: list[SensorReading],
) -> HealthScoreResult | None:
    """
    Calculate a transparent sensor-based health score (0-100) from the asset's
    latest valid readings and short-term trend, completely independent of ML failure probability.
    """
    if not recent_readings:
        return None

    # Order chronologically ascending
    ordered = sorted(recent_readings, key=lambda r: ensure_utc(r.timestamp))
    latest = ordered[-1]
    thresholds = get_effective_thresholds(db, asset.asset_type, asset.asset_id)
    sys_cfg = get_system_config(db)
    good_min = sys_cfg["health_good_min"]
    watch_min = sys_cfg["health_watch_min"]

    weighted_sum = 0.0
    total_weight = 0.0
    abnormalities: list[dict[str, Any]] = []
    component_scores: dict[str, float] = {}

    for param in ("temperature", "vibration", "pressure", "power_draw"):
        cfg = thresholds[param]
        weight = float(cfg.get("weight", 0.25))
        val = float(getattr(latest, param))
        p_score, status_label = _parameter_health_score(val, cfg)
        component_scores[param] = p_score
        weighted_sum += p_score * weight
        total_weight += weight

        if status_label != "Normal":
            abnormalities.append(
                {
                    "parameter": param,
                    "value": round(val, 3),
                    "unit": cfg["unit"],
                    "normal_range": f"{cfg['normal_min']} - {cfg['normal_max']} {cfg['unit']}",
                    "severity": status_label,
                    "component_score": p_score,
                }
            )

    base_score = weighted_sum / max(total_weight, 1e-6)

    # Trend adjustment: penalize rapid upward drift in temperature or vibration over last up to 5 readings
    trend_penalty = 0.0
    if len(ordered) >= 3:
        window = ordered[-min(len(ordered), 5) :]
        for param in ("temperature", "vibration"):
            cfg = thresholds[param]
            span = max(float(cfg["critical_max"]) - float(cfg["normal_max"]), 1.0)
            delta = float(getattr(window[-1], param)) - float(getattr(window[0], param))
            if delta > 0:
                trend_penalty += min(6.0, (delta / span) * 10.0)

    final_score = round(max(0.0, min(100.0, base_score - trend_penalty)), 1)

    if final_score >= good_min:
        band = "Good"
    elif final_score >= watch_min:
        band = "Watch"
    else:
        band = "Critical"

    prev_score = asset.current_health_score
    if prev_score is None:
        trend = "Stable"
    elif final_score - prev_score >= 2.0:
        trend = "Improving"
    elif prev_score - final_score >= 2.0:
        trend = "Declining"
    else:
        trend = "Stable"

    return HealthScoreResult(
        score=final_score,
        previous_score=prev_score,
        band=band,
        trend=trend,
        abnormalities=abnormalities,
        component_scores=component_scores,
    )
