"""
Offline ML Training Pipeline for Nectar AssetGuard.

1. Generates synthetic multi-asset degradation time-series data.
2. Computes exploratory data analysis (EDA) summary.
3. Engineers strictly causal rolling features (no future leakage).
4. Performs asset-grouped train/test split (GroupShuffleSplit) so no asset appears in both train and test.
5. Trains:
   - RandomForestClassifier for failure within 24h (produces predict_proba estimates).
   - RandomForestRegressor on degradation histories for Remaining Useful Life (RUL in operating hours).
6. Evaluates models on held-out test assets and saves artifacts + real evaluation metrics.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit

from app.ml.features import FEATURE_COLUMNS, engineer_features_for_asset_df
from app.simulator.generate_readings import generate_training_dataset

MODEL_VERSION = "rf-assetguard-v1.0"
ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


def train_and_evaluate(seed: int = 42, horizon_hours: int = 24) -> dict:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    raw_df = generate_training_dataset(
        assets_per_type_pattern=6,
        n_steps=72,
        step_minutes=30,
        seed=seed,
        horizon_hours=horizon_hours,
    )

    # Save exploratory data analysis summary
    eda_summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "is_synthetic": True,
        "disclaimer": "Synthetic dataset generated for academic/assessment demonstration; not validated real-world failure distributions.",
        "total_rows": int(len(raw_df)),
        "unique_assets": int(raw_df["asset_id"].nunique()),
        "asset_types": raw_df["asset_type"].value_counts().to_dict(),
        "patterns": raw_df["pattern"].value_counts().to_dict(),
        "failure_label_distribution": raw_df["failure_within_24h"].value_counts().to_dict(),
        "sensor_summary_stats": raw_df[["temperature", "vibration", "pressure", "power_draw", "runtime_hours", "rul_hours"]]
        .describe()
        .round(3)
        .to_dict(),
    }

    # Feature engineering strictly per asset (prevents cross-asset or future leakage)
    engineered_parts: list[pd.DataFrame] = []
    for asset_id, group in raw_df.groupby("asset_id", sort=False):
        asset_type = str(group["asset_type"].iloc[0])
        feat_df = engineer_features_for_asset_df(group, asset_type=asset_type, window=5)
        # Drop the first 2 cold-start rows so training matches MIN_HISTORY_READINGS=3
        engineered_parts.append(feat_df.iloc[2:])

    full_df = pd.concat(engineered_parts, ignore_index=True)

    X = full_df[FEATURE_COLUMNS].astype(float)
    y_cls = full_df["failure_within_24h"].astype(int)
    groups = full_df["asset_id"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
    train_idx, test_idx = next(splitter.split(X, y_cls, groups=groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y_cls.iloc[train_idx], y_cls.iloc[test_idx]

    clf = RandomForestClassifier(
        n_estimators=160,
        max_depth=12,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=seed,
        n_jobs=-1,
    )
    clf.fit(X_train, y_train)

    y_pred = clf.predict(X_test)
    y_prob = clf.predict_proba(X_test)[:, 1]
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])

    cls_metrics = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4) if len(np.unique(y_test)) > 1 else None,
        "confusion_matrix": {
            "labels": ["No Failure (0)", "Failure Within Horizon (1)"],
            "matrix": cm.tolist(),
        },
        "test_samples": int(len(y_test)),
        "train_samples": int(len(y_train)),
        "train_assets": int(groups.iloc[train_idx].nunique()),
        "test_assets": int(groups.iloc[test_idx].nunique()),
    }

    # Train RandomForestRegressor for RUL estimation on degrading/critical histories
    # Cap target at 300 hours so healthy assets remain bounded cleanly
    rul_target = full_df["rul_hours"].clip(lower=0.0, upper=300.0).astype(float)
    y_rul_train = rul_target.iloc[train_idx]
    y_rul_test = rul_target.iloc[test_idx]

    rul_reg = RandomForestRegressor(
        n_estimators=140,
        max_depth=12,
        min_samples_leaf=3,
        random_state=seed,
        n_jobs=-1,
    )
    rul_reg.fit(X_train, y_rul_train)
    rul_pred = rul_reg.predict(X_test)

    rul_metrics = {
        "mae_hours": round(float(mean_absolute_error(y_rul_test, rul_pred)), 2),
        "r2_score": round(float(r2_score(y_rul_test, rul_pred)), 4),
        "target_cap_hours": 300.0,
    }

    # Top global feature importances (for model card transparency; per-prediction uses SHAP)
    importances = sorted(
        [
            {"feature": col, "importance": round(float(imp), 4)}
            for col, imp in zip(FEATURE_COLUMNS, clf.feature_importances_)
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )[:10]

    evaluation_report = {
        "model_version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "prediction_horizon_hours": horizon_hours,
        "split_strategy": "GroupShuffleSplit by asset_id (prevents temporal and asset leakage)",
        "classifier_metrics": cls_metrics,
        "rul_regressor_metrics": rul_metrics,
        "top_global_importances": importances,
        "probability_disclaimer": "Predicted probabilities are Random Forest model estimates derived from synthetic data, not guaranteed real-world failure probabilities.",
    }

    joblib.dump(clf, ARTIFACTS_DIR / "failure_classifier.joblib")
    joblib.dump(rul_reg, ARTIFACTS_DIR / "rul_regressor.joblib")
    (ARTIFACTS_DIR / "feature_columns.json").write_text(json.dumps(FEATURE_COLUMNS, indent=2), encoding="utf-8")
    (ARTIFACTS_DIR / "evaluation_report.json").write_text(json.dumps(evaluation_report, indent=2), encoding="utf-8")
    (ARTIFACTS_DIR / "eda_summary.json").write_text(json.dumps(eda_summary, indent=2), encoding="utf-8")

    return evaluation_report


if __name__ == "__main__":
    report = train_and_evaluate()
    print(json.dumps(report, indent=2))
