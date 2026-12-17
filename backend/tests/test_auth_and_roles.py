from tests.conftest import login_headers


def test_register_and_login(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "New Engineer",
            "email": "new.eng@assetguard.demo",
            "password": "Password123!",
            "role": "Technician",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "Technician"

    bad_login = client.post(
        "/api/auth/login",
        json={"email": "new.eng@assetguard.demo", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/api/auth/login",
        json={"email": "new.eng@assetguard.demo", "password": "Password123!"},
    )
    assert good_login.status_code == 200
    assert "access_token" in good_login.json()


def test_protected_endpoints_require_auth(client):
    assert client.get("/api/assets").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401
    assert client.get("/api/work-orders").status_code == 401


def test_role_based_access_control(client):
    admin_h = login_headers(client, "admin@assetguard.demo", "Admin@1234")
    mgr_h = login_headers(client, "manager@assetguard.demo", "Manager@1234")
    tech_h = login_headers(client, "technician@assetguard.demo", "Tech@1234")

    # Only Admin can list/create users or buildings or register assets
    assert client.get("/api/users", headers=admin_h).status_code == 200
    assert client.get("/api/users", headers=mgr_h).status_code == 403
    assert client.get("/api/users", headers=tech_h).status_code == 403

    asset_payload = {
        "asset_id": "GEN-009",
        "name": "Backup Gen 9",
        "asset_type": "Generator",
        "building_id": 1,
        "location": "Roof",
        "manufacturer": "Cat",
        "model": "C15",
        "installation_date": "2024-01-10",
    }
    assert client.post("/api/assets", json=asset_payload, headers=mgr_h).status_code == 403
    assert client.post("/api/assets", json=asset_payload, headers=tech_h).status_code == 403
    assert client.post("/api/assets", json=asset_payload, headers=admin_h).status_code == 201

    # Manager can create work orders, Technician cannot
    wo_payload = {
        "asset_id": "PUMP-001",
        "title": "Routine bearing check",
        "description": "Inspect vibration mount.",
        "priority": "Medium",
    }
    assert client.post("/api/work-orders", json=wo_payload, headers=tech_h).status_code == 403
    assert client.post("/api/work-orders", json=wo_payload, headers=mgr_h).status_code == 201
