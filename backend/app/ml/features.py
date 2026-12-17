"""
Shared feature engineering for both offline ML training and online inference.

All rolling features use strictly historical/current readings (<= t) so there is zero future data leakage.
"""
from __future__ import annotations

import pandas as pd

from app.services.thresholds import DEFAULT_THRESHOLDS

ASSET_TYPE_LIST = list(DEFAULT_THRESHOLDS.keys())
SENSOR_COLS = ["temperature", "vibration", "pressure", "power_draw"]

FEATURE_COLUMNS = [
    "temperature",
    "vibration",
    "pressure",
    "power_draw",
    "runtime_hours",
    "temp_roll_mean",
    "vib_roll_mean",
    "pres_roll_mean",
    "power_roll_mean",
    "temp_roll_max",
    "vib_roll_max",
    "pres_roll_max",
    "power_roll_max",
    "temp_roc",
    "vib_roc",
    "pres_roc",
    "power_roc",
    "temp_dev_ratio",
    "vib_dev_ratio",
    "pres_dev_ratio",
    "power_dev_ratio",
] + [f"type_{t.lower().replace(' ', '_')}" for t in ASSET_TYPE_LIST]


FEATURE_DISPLAY_NAMES = {
    "temperature": "Current Temperature",
    "vibration": "Current Vibration",
    "pressure": "Current Pressure",
    "power_draw": "Current Power Draw",
    "runtime_hours": "Cumulative Runtime Hours",
    "temp_roll_mean": "Rolling Avg Temperature",
    "vib_roll_mean": "Rolling Avg Vibration",
    "pres_roll_mean": "Rolling Avg Pressure",
    "power_roll_mean": "Rolling Avg Power Draw",
    "temp_roll_max": "Rolling Max Temperature",
    "vib_roll_max": "Rolling Max Vibration",
    "pres_roll_max": "Rolling Max Pressure",
    "power_roll_max": "Rolling Max Power Draw",
    "temp_roc": "Temperature Rate of Change",
    "vib_roc": "Vibration Rate of Change",
    "pres_roc": "Pressure Rate of Change",
    "power_roc": "Power Draw Rate of Change",
    "temp_dev_ratio": "Temperature Deviation vs Normal",
    "vib_dev_ratio": "Vibration Deviation vs Normal",
    "pres_dev_ratio": "Pressure Deviation vs Normal",
    "power_dev_ratio": "Power Deviation vs Normal",
    "reading_count": "Observed Reading Count",
}


def engineer_features_for_asset_df(
    df: pd.DataFrame,
    asset_type: str,
    thresholds_override: dict[str, dict] | None = None,
    window: int = 5,
) -> pd.DataFrame:
    """
    Compute causal rolling features for a single asset sorted chronologically.
    Expects columns: temperature, vibration, pressure, power_draw, runtime_hours, timestamp.
    """
    ordered = df.sort_values("timestamp").reset_index(drop=True).copy()
    cfg_map = thresholds_override or DEFAULT_THRESHOLDS.get(asset_type, DEFAULT_THRESHOLDS["Water Pump"])

    short_map = {
        "temperature": "temp",
        "vibration": "vib",
        "pressure": "pres",
        "power_draw": "power",
    }

    for col, short in short_map.items():
        series = ordered[col].astype(float)
        ordered[f"{short}_roll_mean"] = series.rolling(window=window, min_periods=1).mean()
        ordered[f"{short}_roll_max"] = series.rolling(window=window, min_periods=1).max()
        # Rate of change per step over up to `window` past points
        prev_shifted = series.shift(window - 1).fillna(series.iloc[0])
        denom = ordered.index.to_series().clip(lower=1, upper=window - 1)
        ordered[f"{short}_roc"] = (series - prev_shifted) / denom

        n_min = float(cfg_map[col]["normal_min"])
        n_max = float(cfg_map[col]["normal_max"])
        mid = (n_min + n_max) / 2.0
        half_span = max((n_max - n_min) / 2.0, 1e-6)
        ordered[f"{short}_dev_ratio"] = (series - mid) / half_span

    ordered["reading_count"] = (ordered.index + 1).astype(float)

    for t in ASSET_TYPE_LIST:
        col_name = f"type_{t.lower().replace(' ', '_')}"
        ordered[col_name] = 1.0 if asset_type == t else 0.0

    return ordered
