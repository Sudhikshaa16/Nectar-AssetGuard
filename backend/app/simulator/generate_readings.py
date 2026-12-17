"""
Synthetic Sensor Time-Series Simulator for Nectar AssetGuard.

IMPORTANT LIMITATION:
This generator produces SYNTHETIC time-series telemetry for training, testing,
and demonstration purposes. It does NOT represent validated real-world industrial
equipment failure distributions.

Patterns implemented:
A. Healthy   - Small natural variations around normal operating centers; no simulated failure.
B. Degrading - Progressive time-dependent drift in temperature, vibration, pressure, and power draw.
C. Critical  - Strongly abnormal accelerating patterns reaching simulated failure within 24 hours.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
import numpy as np
import pandas as pd

from app.services.thresholds import DEFAULT_THRESHOLDS

PatternType = Literal["healthy", "degrading", "critical"]
ASSET_TYPES = list(DEFAULT_THRESHOLDS.keys())

DEFAULT_DEMO_FLEET = [
    ("CHILL-001", "Chiller", "healthy"),
    ("PUMP-001", "Water Pump", "degrading"),
    ("GEN-001", "Generator", "critical"),
    ("AHU-001", "Air Handling Unit", "healthy"),
    ("ELEV-001", "Elevator", "degrading"),
]


def _simulate_asset_trajectory(
    *,
    asset_id: str,
    asset_type: str,
    pattern: PatternType,
    n_steps: int,
    step_minutes: int,
    start_time: datetime,
    rng: np.random.Generator,
    horizon_hours: int = 24,
) -> list[dict]:
    cfg = DEFAULT_THRESHOLDS[asset_type]
    temp_cfg = cfg["temperature"]
    vib_cfg = cfg["vibration"]
    pres_cfg = cfg["pressure"]
    pow_cfg = cfg["power_draw"]

    t_mid = (temp_cfg["normal_min"] + temp_cfg["normal_max"]) / 2.0
    t_span = max(temp_cfg["normal_max"] - temp_cfg["normal_min"], 2.0)
    v_mid = (vib_cfg["normal_min"] + vib_cfg["normal_max"]) / 2.0
    p_mid = (pres_cfg["normal_min"] + pres_cfg["normal_max"]) / 2.0
    pw_mid = (pow_cfg["normal_min"] + pow_cfg["normal_max"]) / 2.0

    base_runtime = float(rng.integers(1800, 18000))
    step_hours = step_minutes / 60.0
    total_hours = n_steps * step_hours

    # Define simulated failure time (hours from trajectory start)
    if pattern == "healthy":
        # No imminent failure; simulated maintenance horizon far away
        failure_hour = total_hours + float(rng.uniform(240.0, 500.0))
    elif pattern == "degrading":
        # Fails near or shortly after the end of the generated window
        failure_hour = total_hours + float(rng.uniform(-4.0, 28.0))
    else:  # critical
        # Fails within the prediction horizon
        failure_hour = max(4.0, total_hours - float(rng.uniform(0.0, min(6.0, total_hours * 0.2))))

    rows: list[dict] = []
    # Autocorrelated noise state for realistic sensor inertia
    noise_t = 0.0
    noise_v = 0.0
    noise_p = 0.0
    noise_pw = 0.0

    for i in range(n_steps):
        elapsed_hours = i * step_hours
        ts = start_time + timedelta(minutes=i * step_minutes)
        progress = i / max(n_steps - 1, 1)
        diurnal = np.sin(2 * np.pi * (elapsed_hours / 24.0))

        # AR(1) autocorrelated disturbance
        noise_t = 0.55 * noise_t + rng.normal(0.0, t_span * 0.05)
        noise_v = 0.55 * noise_v + rng.normal(0.0, 0.08)
        noise_p = 0.55 * noise_p + rng.normal(0.0, 0.12)
        noise_pw = 0.55 * noise_pw + rng.normal(0.0, pw_mid * 0.025)

        if pattern == "healthy":
            stress = 0.05 * progress
            temp = t_mid + diurnal * (t_span * 0.12) + noise_t
            vib = v_mid + 0.12 * np.sin(elapsed_hours * 0.4) + noise_v
            pres = p_mid + 0.15 * diurnal + noise_p
            power = pw_mid * (1.0 + 0.04 * diurnal) + noise_pw
        elif pattern == "degrading":
            # Smooth accelerating degradation curve
            wear = (progress ** 1.65)
            temp_target = temp_cfg["warning_max"] + 0.35 * (temp_cfg["critical_max"] - temp_cfg["warning_max"])
            vib_target = vib_cfg["warning_max"] + 0.45 * (vib_cfg["critical_max"] - vib_cfg["warning_max"])
            pres_target = pres_cfg["warning_max"] + 0.25 * (pres_cfg["critical_max"] - pres_cfg["warning_max"])
            pow_target = pow_cfg["warning_max"] + 0.30 * (pow_cfg["critical_max"] - pow_cfg["warning_max"])

            temp = t_mid + wear * (temp_target - t_mid) + diurnal * (t_span * 0.08) + noise_t
            vib = v_mid + wear * (vib_target - v_mid) + abs(noise_v) * 1.4
            pres = p_mid + wear * (pres_target - p_mid) + noise_p
            power = pw_mid + wear * (pow_target - pw_mid) + noise_pw
            stress = 0.2 + 0.7 * wear
        else:  # critical
            wear = 0.55 + 0.45 * (progress ** 1.35)
            temp_target = temp_cfg["critical_max"] * 1.06
            vib_target = vib_cfg["critical_max"] * 1.12
            pres_target = pres_cfg["critical_max"] * 1.05
            pow_target = pow_cfg["critical_max"] * 1.08

            temp = t_mid + wear * (temp_target - t_mid) + noise_t * 1.4
            vib = v_mid + wear * (vib_target - v_mid) + abs(noise_v) * 2.0
            pres = p_mid + wear * (pres_target - p_mid) + noise_p * 1.4
            power = pw_mid + wear * (pow_target - pw_mid) + noise_pw * 1.5
            stress = 0.75 + 0.25 * progress

        # Clamp strictly within physical validity bounds (still allowing critical breaches!)
        temp = float(np.clip(temp, temp_cfg["valid_min"] + 0.5, temp_cfg["valid_max"] - 0.5))
        vib = float(np.clip(vib, max(0.05, vib_cfg["valid_min"]), vib_cfg["valid_max"] - 0.5))
        pres = float(np.clip(pres, max(0.05, pres_cfg["valid_min"]), pres_cfg["valid_max"] - 0.5))
        power = float(np.clip(power, max(0.1, pow_cfg["valid_min"]), pow_cfg["valid_max"] - 0.5))
        runtime_hours = round(base_runtime + elapsed_hours, 2)

        hours_remaining = max(0.0, failure_hour - elapsed_hours)
        failure_within_horizon = int(hours_remaining <= horizon_hours)

        rows.append(
            {
                "asset_id": asset_id,
                "asset_type": asset_type,
                "pattern": pattern,
                "temperature": round(temp, 2),
                "vibration": round(vib, 2),
                "pressure": round(pres, 2),
                "power_draw": round(power, 2),
                "runtime_hours": runtime_hours,
                "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "operating_stress_index": round(float(stress), 3),
                "rul_hours": round(hours_remaining, 2),
                "failure_within_24h": failure_within_horizon,
                "is_synthetic": True,
            }
        )

    return rows


def generate_training_dataset(
    *,
    assets_per_type_pattern: int = 4,
    n_steps: int = 72,
    step_minutes: int = 30,
    seed: int = 42,
    horizon_hours: int = 24,
) -> pd.DataFrame:
    """Generate a balanced, labelled synthetic time-series dataset across all 5 asset types."""
    rng = np.random.default_rng(seed)
    base_start = datetime(2026, 11, 1, 0, 0, 0, tzinfo=timezone.utc)
    all_rows: list[dict] = []

    for asset_type in ASSET_TYPES:
        prefix = asset_type.upper().replace(" ", "")[:4]
        for pattern in ("healthy", "degrading", "critical"):
            for idx in range(assets_per_type_pattern):
                aid = f"SIM-{prefix}-{pattern[:3].upper()}-{idx + 1:02d}"
                offset_hours = int(rng.integers(0, 72))
                rows = _simulate_asset_trajectory(
                    asset_id=aid,
                    asset_type=asset_type,
                    pattern=pattern,  # type: ignore[arg-type]
                    n_steps=n_steps,
                    step_minutes=step_minutes,
                    start_time=base_start + timedelta(hours=offset_hours),
                    rng=rng,
                    horizon_hours=horizon_hours,
                )
                all_rows.extend(rows)

    return pd.DataFrame(all_rows)


def generate_demo_readings(
    *,
    n_steps: int = 24,
    step_minutes: int = 20,
    seed: int = 42,
    end_time: datetime | None = None,
) -> pd.DataFrame:
    """Generate realistic recent telemetry ending near `end_time` for the seeded demo fleet."""
    rng = np.random.default_rng(seed)
    end_dt = end_time or datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(minutes=(n_steps - 1) * step_minutes)

    all_rows: list[dict] = []
    for asset_id, asset_type, pattern in DEFAULT_DEMO_FLEET:
        rows = _simulate_asset_trajectory(
            asset_id=asset_id,
            asset_type=asset_type,
            pattern=pattern,  # type: ignore[arg-type]
            n_steps=n_steps,
            step_minutes=step_minutes,
            start_time=start_dt,
            rng=rng,
        )
        all_rows.extend(rows)
    return pd.DataFrame(all_rows)


def push_readings_to_api(
    df: pd.DataFrame,
    *,
    api_base: str,
    email: str,
    password: str,
) -> dict:
    """Authenticate and stream simulated sensor readings to POST /api/sensors/readings."""
    with httpx.Client(base_url=api_base, timeout=15.0) as client:
        login_resp = client.post("/api/auth/login", json={"email": email, "password": password})
        login_resp.raise_for_status()
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        accepted = 0
        rejected = 0
        for _, row in df.iterrows():
            payload = {
                "asset_id": row["asset_id"],
                "temperature": float(row["temperature"]),
                "vibration": float(row["vibration"]),
                "pressure": float(row["pressure"]),
                "power_draw": float(row["power_draw"]),
                "runtime_hours": float(row["runtime_hours"]),
                "timestamp": row["timestamp"],
            }
            resp = client.post("/api/sensors/readings", json=payload, headers=headers)
            if resp.status_code in (200, 201) and resp.json().get("status") == "accepted":
                accepted += 1
            else:
                rejected += 1
        return {"total": len(df), "accepted": accepted, "rejected": rejected}


def main() -> None:
    parser = argparse.ArgumentParser(description="Nectar AssetGuard Synthetic Sensor Simulator")
    parser.add_argument("--mode", choices=["demo", "training"], default="demo")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--steps", type=int, default=24)
    parser.add_argument("--step-minutes", type=int, default=20)
    parser.add_argument("--output", type=str, default="data/sample_sensor_data.csv")
    parser.add_argument("--push-api", action="store_true", help="Send generated readings to running backend API")
    parser.add_argument("--api-url", type=str, default="http://localhost:8000")
    parser.add_argument("--email", type=str, default="admin@assetguard.demo")
    parser.add_argument("--password", type=str, default="Admin@1234")
    args = parser.parse_args()

    if args.mode == "training":
        df = generate_training_dataset(n_steps=args.steps, step_minutes=args.step_minutes, seed=args.seed)
    else:
        df = generate_demo_readings(n_steps=args.steps, step_minutes=args.step_minutes, seed=args.seed)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Save clean API/CSV-upload columns for demo mode, full labelled columns for training mode
    if args.mode == "demo":
        export_cols = ["asset_id", "temperature", "vibration", "pressure", "power_draw", "runtime_hours", "timestamp"]
        df[export_cols].to_csv(out_path, index=False)
    else:
        df.to_csv(out_path, index=False)

    print(
        json.dumps(
            {
                "mode": args.mode,
                "rows_generated": len(df),
                "assets": sorted(df["asset_id"].unique().tolist()),
                "output_csv": str(out_path),
                "note": "Synthetic dataset generated for demonstration and ML training; does not represent validated real-world industrial failure distributions.",
            },
            indent=2,
        )
    )

    if args.push_api:
        summary = push_readings_to_api(df, api_base=args.api_url, email=args.email, password=args.password)
        print("API Push Summary:", json.dumps(summary))


if __name__ == "__main__":
    main()
