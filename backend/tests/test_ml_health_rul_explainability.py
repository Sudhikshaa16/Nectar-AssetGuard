from datetime import datetime, timedelta, timezone
from tests.conftest import login_headers


def test_ml_prediction_health_score_shap_rul_and_llm_fallback(client):
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    now = datetime.now(timezone.utc)

    # Feed 5 progressive degrading readings ending near now
    for i in range(5):
        ts = (now - timedelta(minutes=(4 - i) * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        res = client.post(
            "/api/sensors/readings",
            json={
                "asset_id": "PUMP-001",
                "temperature": 62.0 + i * 6.5,
                "vibration": 3.0 + i * 1.1,
                "pressure": 5.5 + i * 1.1,
                "power_draw": 15.0 + i * 2.8,
                "runtime_hours": 5000 + i * 0.2,
                "timestamp": ts,
            },
            headers=mgr_h,
        )
        assert res.status_code == 201

    pred_resp = client.post("/api/predictions/run/PUMP-001", headers=mgr_h)
    assert pred_resp.status_code == 200
    pred = pred_resp.json()

    assert pred["status"] == "ok"
    assert pred["is_probability_estimate"] is True
    assert 0.0 <= pred["failure_probability"] <= 1.0
    assert pred["failure_probability"] > 0.5
    assert 0 <= pred["health_score"] <= 100
    assert pred["health_band"] in ("Good", "Watch", "Critical")

    # RUL assertions
    assert pred["rul_hours"] is not None
    assert pred["rul_lower_hours"] <= pred["rul_hours"] <= pred["rul_upper_hours"]
    assert "RandomForestRegressor" in pred["rul_method"]

    # SHAP individual explanation assertions
    expl = pred["explanation"]
    assert "top_contributors" in expl and len(expl["top_contributors"]) > 0
    first = expl["top_contributors"][0]
    assert first["direction"] in ("increases_risk", "decreases_risk", "neutral")
    assert "normal_range" in first

    # Model evaluation card endpoint
    model_info = client.get("/api/predictions/model-info", headers=mgr_h)
    assert model_info.status_code == 200
    cls_metrics = model_info.json()["evaluation_report"]["classifier_metrics"]
    assert cls_metrics["accuracy"] > 0.7

    # LLM deterministic fallback (since GEMINI_API_KEY is unset in test env)
    rec = client.get("/api/predictions/PUMP-001/recommendation", headers=mgr_h)
    assert rec.status_code == 200
    rec_json = rec.json()
    assert rec_json["is_fallback"] is True
    assert rec_json["source"] == "deterministic_fallback"
    assert len(rec_json["recommended_inspection_steps"]) >= 2
