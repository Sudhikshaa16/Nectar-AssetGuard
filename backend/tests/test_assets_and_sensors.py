from datetime import datetime, timedelta, timezone
from tests.conftest import login_headers


def test_asset_create_filter_update_and_archive_preserves_history(client):
    admin_h = login_headers(client, "admin@assetguard.demo", "Admin@1234")

    # Create asset
    res = client.post(
        "/api/assets",
        json={
            "asset_id": "AHU-101",
            "name": "East Wing AHU",
            "asset_type": "Air Handling Unit",
            "building_id": 1,
            "location": "Floor 2",
            "manufacturer": "Carrier",
            "model": "39HQ",
            "installation_date": "2024-05-01",
        },
        headers=admin_h,
    )
    assert res.status_code == 201

    # Search & filter
    search_res = client.get("/api/assets?search=East+Wing", headers=admin_h)
    assert search_res.status_code == 200
    assert any(a["asset_id"] == "AHU-101" for a in search_res.json())

    # Ingest reading for AHU-101
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ing = client.post(
        "/api/sensors/readings",
        json={
            "asset_id": "AHU-101",
            "temperature": 22.0,
            "vibration": 1.1,
            "pressure": 1.2,
            "power_draw": 9.0,
            "runtime_hours": 1200,
            "timestamp": now_iso,
        },
        headers=admin_h,
    )
    assert ing.status_code == 201

    # Archive asset -> excluded from default list, but detail & readings preserved
    arch = client.post("/api/assets/AHU-101/archive", headers=admin_h)
    assert arch.status_code == 200
    assert arch.json()["is_archived"] is True

    default_list = client.get("/api/assets", headers=admin_h).json()
    assert not any(a["asset_id"] == "AHU-101" for a in default_list)

    detail = client.get("/api/assets/AHU-101", headers=admin_h)
    assert detail.status_code == 200
    assert len(detail.json()["sensor_readings"]) == 1


def test_sensor_rest_ingestion_and_csv_upload_report(client):
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    base_ts = datetime.now(timezone.utc) - timedelta(minutes=30)

    # Single REST reading
    ts1 = base_ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    r1 = client.post(
        "/api/sensors/readings",
        json={
            "asset_id": "PUMP-001",
            "temperature": 52.0,
            "vibration": 1.8,
            "pressure": 4.8,
            "power_draw": 12.5,
            "runtime_hours": 4500,
            "timestamp": ts1,
        },
        headers=mgr_h,
    )
    assert r1.status_code == 201
    assert r1.json()["status"] == "accepted"

    # CSV upload containing: 2 valid rows, 1 duplicate row, 1 impossible negative vibration row, 1 unknown asset row
    ts2 = (base_ts + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts3 = (base_ts + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts4 = (base_ts + timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%SZ")
    csv_content = "\n".join(
        [
            "asset_id,temperature,vibration,pressure,power_draw,runtime_hours,timestamp",
            f"PUMP-001,53.0,1.9,4.9,12.7,4500.2,{ts2}",
            f"PUMP-001,54.0,2.0,5.0,12.8,4500.4,{ts3}",
            f"PUMP-001,52.0,1.8,4.8,12.5,4500,{ts1}",  # Duplicate
            f"PUMP-001,55.0,-3.5,5.0,13.0,4500.5,{ts4}",  # Impossible negative vibration
            f"NO-SUCH-ASSET,55.0,1.5,5.0,13.0,100,{ts4}",  # Unknown asset
        ]
    )
    upload = client.post(
        "/api/sensors/upload-csv",
        files={"file": ("batch.csv", csv_content.encode("utf-8"), "text/csv")},
        headers=mgr_h,
    )
    assert upload.status_code == 200
    rep = upload.json()
    assert rep["total_rows"] == 5
    assert rep["accepted_count"] == 2
    assert rep["duplicate_count"] == 1
    assert rep["rejected_count"] == 2
    assert len(rep["rejected_records"]) == 3
