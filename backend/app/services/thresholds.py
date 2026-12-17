"""Default sensor thresholds and system configuration helpers."""
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AssetThreshold, SystemSetting

DEFAULT_THRESHOLDS: dict[str, dict[str, dict[str, float | str | None]]] = {
    "Chiller": {
        "temperature": {
            "unit": "°C",
            "normal_min": 6.0,
            "normal_max": 16.0,
            "warning_min": 3.0,
            "warning_max": 22.0,
            "critical_min": 1.0,
            "critical_max": 28.0,
            "valid_min": 0.0,
            "valid_max": 90.0,
            "weight": 0.30,
        },
        "vibration": {
            "unit": "mm/s",
            "normal_min": 0.3,
            "normal_max": 2.5,
            "warning_min": None,
            "warning_max": 4.2,
            "critical_min": None,
            "critical_max": 6.5,
            "valid_min": 0.0,
            "valid_max": 30.0,
            "weight": 0.25,
        },
        "pressure": {
            "unit": "bar",
            "normal_min": 2.5,
            "normal_max": 6.0,
            "warning_min": 1.8,
            "warning_max": 8.0,
            "critical_min": 1.0,
            "critical_max": 10.5,
            "valid_min": 0.0,
            "valid_max": 25.0,
            "weight": 0.25,
        },
        "power_draw": {
            "unit": "kW",
            "normal_min": 35.0,
            "normal_max": 95.0,
            "warning_min": 15.0,
            "warning_max": 115.0,
            "critical_min": None,
            "critical_max": 135.0,
            "valid_min": 0.0,
            "valid_max": 400.0,
            "weight": 0.20,
        },
        "runtime_hours": {
            "unit": "hrs",
            "normal_min": 0.0,
            "normal_max": 40000.0,
            "warning_min": None,
            "warning_max": 48000.0,
            "critical_min": None,
            "critical_max": 58000.0,
            "valid_min": 0.0,
            "valid_max": 250000.0,
            "weight": 0.0,
        },
    },
    "Water Pump": {
        "temperature": {
            "unit": "°C",
            "normal_min": 30.0,
            "normal_max": 65.0,
            "warning_min": 10.0,
            "warning_max": 78.0,
            "critical_min": None,
            "critical_max": 90.0,
            "valid_min": -5.0,
            "valid_max": 160.0,
            "weight": 0.25,
        },
        "vibration": {
            "unit": "mm/s",
            "normal_min": 0.4,
            "normal_max": 3.0,
            "warning_min": None,
            "warning_max": 5.0,
            "critical_min": None,
            "critical_max": 7.5,
            "valid_min": 0.0,
            "valid_max": 35.0,
            "weight": 0.30,
        },
        "pressure": {
            "unit": "bar",
            "normal_min": 3.0,
            "normal_max": 6.5,
            "warning_min": 1.8,
            "warning_max": 8.5,
            "critical_min": 1.0,
            "critical_max": 10.5,
            "valid_min": 0.0,
            "valid_max": 30.0,
            "weight": 0.25,
        },
        "power_draw": {
            "unit": "kW",
            "normal_min": 8.0,
            "normal_max": 18.0,
            "warning_min": 4.0,
            "warning_max": 22.0,
            "critical_min": None,
            "critical_max": 27.0,
            "valid_min": 0.0,
            "valid_max": 100.0,
            "weight": 0.20,
        },
        "runtime_hours": {
            "unit": "hrs",
            "normal_min": 0.0,
            "normal_max": 35000.0,
            "warning_min": None,
            "warning_max": 42000.0,
            "critical_min": None,
            "critical_max": 52000.0,
            "valid_min": 0.0,
            "valid_max": 250000.0,
            "weight": 0.0,
        },
    },
    "Generator": {
        "temperature": {
            "unit": "°C",
            "normal_min": 65.0,
            "normal_max": 92.0,
            "warning_min": 35.0,
            "warning_max": 102.0,
            "critical_min": None,
            "critical_max": 112.0,
            "valid_min": -10.0,
            "valid_max": 200.0,
            "weight": 0.30,
        },
        "vibration": {
            "unit": "mm/s",
            "normal_min": 0.8,
            "normal_max": 4.0,
            "warning_min": None,
            "warning_max": 6.5,
            "critical_min": None,
            "critical_max": 9.0,
            "valid_min": 0.0,
            "valid_max": 40.0,
            "weight": 0.25,
        },
        "pressure": {
            "unit": "bar",
            "normal_min": 3.0,
            "normal_max": 5.5,
            "warning_min": 2.0,
            "warning_max": 7.0,
            "critical_min": 1.2,
            "critical_max": 8.5,
            "valid_min": 0.0,
            "valid_max": 20.0,
            "weight": 0.25,
        },
        "power_draw": {
            "unit": "kW",
            "normal_min": 40.0,
            "normal_max": 160.0,
            "warning_min": 15.0,
            "warning_max": 190.0,
            "critical_min": None,
            "critical_max": 220.0,
            "valid_min": 0.0,
            "valid_max": 600.0,
            "weight": 0.20,
        },
        "runtime_hours": {
            "unit": "hrs",
            "normal_min": 0.0,
            "normal_max": 30000.0,
            "warning_min": None,
            "warning_max": 38000.0,
            "critical_min": None,
            "critical_max": 46000.0,
            "valid_min": 0.0,
            "valid_max": 250000.0,
            "weight": 0.0,
        },
    },
    "Air Handling Unit": {
        "temperature": {
            "unit": "°C",
            "normal_min": 16.0,
            "normal_max": 28.0,
            "warning_min": 10.0,
            "warning_max": 35.0,
            "critical_min": 5.0,
            "critical_max": 45.0,
            "valid_min": -10.0,
            "valid_max": 100.0,
            "weight": 0.25,
        },
        "vibration": {
            "unit": "mm/s",
            "normal_min": 0.3,
            "normal_max": 2.2,
            "warning_min": None,
            "warning_max": 4.0,
            "critical_min": None,
            "critical_max": 6.0,
            "valid_min": 0.0,
            "valid_max": 25.0,
            "weight": 0.30,
        },
        "pressure": {
            "unit": "bar",
            "normal_min": 0.5,
            "normal_max": 2.0,
            "warning_min": 0.2,
            "warning_max": 3.0,
            "critical_min": 0.1,
            "critical_max": 4.0,
            "valid_min": 0.0,
            "valid_max": 15.0,
            "weight": 0.25,
        },
        "power_draw": {
            "unit": "kW",
            "normal_min": 4.0,
            "normal_max": 15.0,
            "warning_min": 1.5,
            "warning_max": 20.0,
            "critical_min": None,
            "critical_max": 26.0,
            "valid_min": 0.0,
            "valid_max": 100.0,
            "weight": 0.20,
        },
        "runtime_hours": {
            "unit": "hrs",
            "normal_min": 0.0,
            "normal_max": 45000.0,
            "warning_min": None,
            "warning_max": 52000.0,
            "critical_min": None,
            "critical_max": 62000.0,
            "valid_min": 0.0,
            "valid_max": 250000.0,
            "weight": 0.0,
        },
    },
    "Elevator": {
        "temperature": {
            "unit": "°C",
            "normal_min": 25.0,
            "normal_max": 52.0,
            "warning_min": 10.0,
            "warning_max": 65.0,
            "critical_min": None,
            "critical_max": 78.0,
            "valid_min": -5.0,
            "valid_max": 140.0,
            "weight": 0.25,
        },
        "vibration": {
            "unit": "mm/s",
            "normal_min": 0.2,
            "normal_max": 1.8,
            "warning_min": None,
            "warning_max": 3.2,
            "critical_min": None,
            "critical_max": 5.0,
            "valid_min": 0.0,
            "valid_max": 25.0,
            "weight": 0.35,
        },
        "pressure": {
            "unit": "bar",
            "normal_min": 1.0,
            "normal_max": 4.5,
            "warning_min": 0.5,
            "warning_max": 6.5,
            "critical_min": 0.2,
            "critical_max": 8.5,
            "valid_min": 0.0,
            "valid_max": 25.0,
            "weight": 0.15,
        },
        "power_draw": {
            "unit": "kW",
            "normal_min": 6.0,
            "normal_max": 22.0,
            "warning_min": 2.0,
            "warning_max": 28.0,
            "critical_min": None,
            "critical_max": 35.0,
            "valid_min": 0.0,
            "valid_max": 120.0,
            "weight": 0.25,
        },
        "runtime_hours": {
            "unit": "hrs",
            "normal_min": 0.0,
            "normal_max": 40000.0,
            "warning_min": None,
            "warning_max": 48000.0,
            "critical_min": None,
            "critical_max": 56000.0,
            "valid_min": 0.0,
            "valid_max": 250000.0,
            "weight": 0.0,
        },
    },
}

DEFAULT_SYSTEM_SETTINGS = {
    "stale_interval_minutes": (str(settings.STALE_INTERVAL_MINUTES), "Expected sensor sampling interval before data is flagged stale (minutes)"),
    "prediction_horizon_hours": (str(settings.PREDICTION_HORIZON_HOURS), "Failure prediction lookahead horizon (hours)"),
    "health_good_min": ("80", "Minimum score for Good health band (80-100)"),
    "health_watch_min": ("50", "Minimum score for Watch health band (50-79)"),
    "high_risk_threshold": (str(settings.HIGH_RISK_THRESHOLD), "Probability threshold for High Risk alerts"),
}


def ensure_default_thresholds_and_settings(db: Session) -> None:
    """Seed missing asset-type thresholds and system settings idempotently."""
    existing_type_defaults = {
        (t.asset_type, t.parameter)
        for t in db.query(AssetThreshold).filter(AssetThreshold.asset_id.is_(None)).all()
    }
    for asset_type, params in DEFAULT_THRESHOLDS.items():
        for param, cfg in params.items():
            if (asset_type, param) not in existing_type_defaults:
                db.add(
                    AssetThreshold(
                        asset_type=asset_type,
                        asset_id=None,
                        parameter=param,
                        unit=str(cfg["unit"]),
                        normal_min=float(cfg["normal_min"]),
                        normal_max=float(cfg["normal_max"]),
                        warning_min=float(cfg["warning_min"]) if cfg["warning_min"] is not None else None,
                        warning_max=float(cfg["warning_max"]),
                        critical_min=float(cfg["critical_min"]) if cfg["critical_min"] is not None else None,
                        critical_max=float(cfg["critical_max"]),
                        valid_min=float(cfg["valid_min"]),
                        valid_max=float(cfg["valid_max"]),
                        weight=float(cfg["weight"]),
                    )
                )

    existing_keys = {s.key for s in db.query(SystemSetting).all()}
    for key, (val, desc) in DEFAULT_SYSTEM_SETTINGS.items():
        if key not in existing_keys:
            db.add(SystemSetting(key=key, value=val, description=desc))

    db.commit()


def get_effective_thresholds(db: Session, asset_type: str, asset_id: str | None = None) -> dict[str, dict]:
    """Resolve thresholds: per-asset overrides take precedence over asset-type defaults."""
    resolved: dict[str, dict] = {}
    type_defaults = DEFAULT_THRESHOLDS.get(asset_type, DEFAULT_THRESHOLDS["Water Pump"])
    for param, cfg in type_defaults.items():
        resolved[param] = dict(cfg)

    db_defaults = (
        db.query(AssetThreshold)
        .filter(AssetThreshold.asset_type == asset_type, AssetThreshold.asset_id.is_(None))
        .all()
    )
    for row in db_defaults:
        resolved[row.parameter] = _row_to_dict(row)

    if asset_id:
        overrides = (
            db.query(AssetThreshold)
            .filter(AssetThreshold.asset_id == asset_id)
            .all()
        )
        for row in overrides:
            resolved[row.parameter] = _row_to_dict(row)

    return resolved


def _row_to_dict(row: AssetThreshold) -> dict:
    return {
        "unit": row.unit,
        "normal_min": row.normal_min,
        "normal_max": row.normal_max,
        "warning_min": row.warning_min,
        "warning_max": row.warning_max,
        "critical_min": row.critical_min,
        "critical_max": row.critical_max,
        "valid_min": row.valid_min,
        "valid_max": row.valid_max,
        "weight": row.weight,
    }


def get_system_config(db: Session) -> dict[str, float]:
    rows = {s.key: s.value for s in db.query(SystemSetting).all()}
    return {
        "stale_interval_minutes": float(rows.get("stale_interval_minutes", settings.STALE_INTERVAL_MINUTES)),
        "prediction_horizon_hours": float(rows.get("prediction_horizon_hours", settings.PREDICTION_HORIZON_HOURS)),
        "health_good_min": float(rows.get("health_good_min", 80)),
        "health_watch_min": float(rows.get("health_watch_min", 50)),
        "high_risk_threshold": float(rows.get("high_risk_threshold", settings.HIGH_RISK_THRESHOLD)),
    }
