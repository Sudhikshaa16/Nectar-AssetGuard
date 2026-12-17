from datetime import datetime, timedelta, timezone

from app.models import QuarantinedReading, SensorReading
from tests.conftest import login_headers


def test_edge_case_impossible_chiller_negative_temp_is_quarantined(client, db_session):
    admin_h = login_headers(client, "admin@assetguard.demo", "Admin@1234")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Running Chiller reporting -18.5C is physically impossible -> quarantine, do NOT store in SensorReading
    bad = client.post(
        "/api/sensors/readings",
        json={
            "asset_id": "CHILL-001",
            "temperature": -18.5,
            "vibration": 1.2,
            "pressure": 4.2,
            "power_draw": 60.0,
            "runtime_hours": 1500,
            "timestamp": now_iso,
        },
        headers=admin_h,
    )
    assert bad.status_code == 422
    assert bad.json()["status"] == "quarantined"
    assert "Impossible/out-of-bounds" in bad.json()["validation_reason"]

    assert db_session.query(SensorReading).filter(SensorReading.asset_id == "CHILL-001").count() == 0
    assert db_session.query(QuarantinedReading).filter(QuarantinedReading.asset_id == "CHILL-001").count() == 1

    # Genuine high abnormal reading (30.0C) IS physically valid and must remain available for failure detection
    abnormal_valid = client.post(
        "/api/sensors/readings",
        json={
            "asset_id": "CHILL-001",
            "temperature": 30.0,
            "vibration": 6.8,
            "pressure": 10.8,
            "power_draw": 138.0,
            "runtime_hours": 1501,
            "timestamp": now_iso,
        },
        headers=admin_h,
    )
    assert abnormal_valid.status_code == 201
    assert abnormal_valid.json()["reading"]["quality_status"] == "abnormal"
    assert abnormal_valid.json()["health_band"] == "Critical"


def test_edge_case_new_asset_without_history_returns_insufficient_data(client):
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    pred = client.post("/api/predictions/run/PUMP-NEW", headers=mgr_h)
    assert pred.status_code == 200
    body = pred.json()
    assert body["status"] == "insufficient_data"
    assert body["prediction_result"] == "Insufficient Data"
    assert body["failure_probability"] is None
    assert body["rul_hours"] is None


def test_edge_case_stale_readings_prevent_current_prediction(client):
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    old_base = datetime.now(timezone.utc) - timedelta(hours=5)

    for i in range(4):
        ts = (old_base + timedelta(minutes=i * 10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        res = client.post(
            "/api/sensors/readings",
            json={
                "asset_id": "PUMP-001",
                "temperature": 48.0,
                "vibration": 1.6,
                "pressure": 4.5,
                "power_draw": 12.0,
                "runtime_hours": 3000 + i,
                "timestamp": ts,
            },
            headers=mgr_h,
        )
        assert res.status_code == 201

    pred = client.post("/api/predictions/run/PUMP-001", headers=mgr_h)
    assert pred.status_code == 200
    data = pred.json()
    assert data["status"] == "stale_data"
    assert data["prediction_result"] == "Stale Data"
    assert data["failure_probability"] is None
    assert data["rul_hours"] is None

    # Verify stale_data alert was generated
    alerts = client.get("/api/alerts?asset_id=PUMP-001", headers=mgr_h).json()
    assert any(a["alert_category"] == "stale_data" for a in alerts)
