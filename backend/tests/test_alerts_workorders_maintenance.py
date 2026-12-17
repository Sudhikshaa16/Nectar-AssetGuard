from datetime import datetime, timedelta, timezone
from tests.conftest import login_headers


def test_alert_deduplication_and_full_work_order_lifecycle(client):
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    tech1_h = login_headers(client, "technician@assetguard.demo", "Tech@1234")
    tech2_h = login_headers(client, "elena.tech@assetguard.demo", "Tech@1234")
    admin_h = login_headers(client, "admin@assetguard.demo", "Admin@1234")

    now = datetime.now(timezone.utc)
    # Ingest 4 critical readings -> should trigger alerts and DEDUPLICATE repeated detections
    for i in range(4):
        ts = (now - timedelta(minutes=(3 - i) * 5)).strftime("%Y-%m-%dT%H:%M:%SZ")
        res = client.post(
            "/api/sensors/readings",
            json={
                "asset_id": "PUMP-001",
                "temperature": 95.0,
                "vibration": 8.2,
                "pressure": 11.0,
                "power_draw": 28.0,
                "runtime_hours": 6000 + i * 0.1,
                "timestamp": ts,
            },
            headers=mgr_h,
        )
        assert res.status_code == 201

    alerts = client.get("/api/alerts?asset_id=PUMP-001", headers=mgr_h).json()
    critical_health_alerts = [a for a in alerts if a["issue_key"] == "critical_health"]
    assert len(critical_health_alerts) == 1
    assert critical_health_alerts[0]["occurrence_count"] >= 4
    alert_id = critical_health_alerts[0]["id"]

    # Create work order from alert
    wo_resp = client.post(f"/api/alerts/{alert_id}/work-order", headers=mgr_h)
    assert wo_resp.status_code == 201
    wo = wo_resp.json()
    wo_id = wo["id"]

    # Attempting to create a second work order from the same active alert must fail (409)
    dup_wo = client.post(f"/api/alerts/{alert_id}/work-order", headers=mgr_h)
    assert dup_wo.status_code == 409

    # Assign work order to Tech One
    users = client.get("/api/users/technicians", headers=mgr_h).json()
    tech1_id = next(u["id"] for u in users if u["email"] == "technician@assetguard.demo")

    assign_resp = client.patch(
        f"/api/work-orders/{wo_id}/assign",
        json={"assigned_to_id": tech1_id, "priority": "Critical"},
        headers=mgr_h,
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["status"] == "Assigned"

    # Tech Two (not assigned) cannot view or update Tech One's work order
    assert client.get(f"/api/work-orders/{wo_id}", headers=tech2_h).status_code == 403
    assert (
        client.patch(
            f"/api/work-orders/{wo_id}",
            json={"status": "In Progress"},
            headers=tech2_h,
        ).status_code
        == 403
    )

    # Tech One starts and completes work order
    start_resp = client.patch(
        f"/api/work-orders/{wo_id}",
        json={"status": "In Progress", "inspection_notes": "Bearing race scored."},
        headers=tech1_h,
    )
    assert start_resp.status_code == 200
    assert start_resp.json()["status"] == "In Progress"

    complete_resp = client.patch(
        f"/api/work-orders/{wo_id}",
        json={
            "status": "Completed",
            "inspection_notes": "Bearing race scored and mechanical seal weeping.",
            "repair_actions": "Replaced pump mechanical seal and drive-end bearing.",
            "maintenance_type": "Corrective",
        },
        headers=tech1_h,
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "Completed"
    assert complete_resp.json()["completed_at"] is not None

    # Verify MaintenanceRecord created
    maint = client.get("/api/maintenance?asset_id=PUMP-001", headers=mgr_h).json()
    assert len(maint) == 1
    assert maint[0]["work_order_id"] == wo_id

    # Verify alert resolved via work order completion
    refreshed_alerts = client.get("/api/alerts?asset_id=PUMP-001", headers=mgr_h).json()
    linked_alert = next(a for a in refreshed_alerts if a["id"] == alert_id)
    assert linked_alert["status"] == "Resolved"

    # CRITICAL REQUIREMENT: Asset health score must NOT automatically become Good merely on work order completion!
    asset_detail = client.get("/api/assets/PUMP-001", headers=admin_h).json()
    assert asset_detail["asset"]["health_band"] == "Critical"
