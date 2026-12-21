from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import (
    PASSWORD,
    create_user,
    csrf_header,
    login,
    logout,
    setup_super_admin,
)


def test_create_and_list_users(client):
    setup_super_admin(client)
    response = create_user(client, "operator1", "NETWORK_OPERATOR", full_name="Network Operator")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["role"] == "NETWORK_OPERATOR"
    assert "password_hash" not in body

    listing = client.get("/api/users")
    assert listing.status_code == 200
    data = listing.json()
    assert data["total"] == 2
    usernames = {item["username"] for item in data["users"]}
    assert {"rootadmin", "operator1"} <= usernames

    filtered = client.get("/api/users", params={"role": "NETWORK_OPERATOR"})
    assert filtered.json()["total"] == 1
    searched = client.get("/api/users", params={"search": "operator"})
    assert searched.json()["total"] == 1


def test_duplicate_user_rejected(client):
    setup_super_admin(client)
    assert create_user(client, "dupe", "VIEWER").status_code == 200
    response = create_user(client, "dupe", "VIEWER")
    assert response.status_code == 400
    assert "already" in response.text.lower()


def test_role_assignment(client):
    setup_super_admin(client)
    user_id = create_user(client, "viewer2", "VIEWER").json()["id"]
    response = client.patch(
        f"/api/users/{user_id}",
        json={"role": "NETWORK_OPERATOR"},
        headers=csrf_header(client),
    )
    assert response.status_code == 200
    assert response.json()["role"] == "NETWORK_OPERATOR"


def test_reset_password_invalidates_sessions(client):
    setup_super_admin(client)
    user_id = create_user(client, "viewer3", "VIEWER").json()["id"]

    with TestClient(app) as viewer_client:
        assert login(viewer_client, "viewer3").status_code == 200
        assert viewer_client.get("/api/auth/me").status_code == 200

        reset = client.post(
            f"/api/users/{user_id}/reset-password",
            json={},
            headers=csrf_header(client),
        )
        assert reset.status_code == 200
        temp_password = reset.json()["temporary_password"]
        assert temp_password != PASSWORD

        assert viewer_client.get("/api/auth/me").status_code == 401
        assert login(viewer_client, "viewer3", temp_password).status_code == 200


def test_delete_user(client):
    setup_super_admin(client)
    user_id = create_user(client, "tobedeleted", "VIEWER").json()["id"]
    response = client.delete(f"/api/users/{user_id}", headers=csrf_header(client))
    assert response.status_code == 200
    assert client.get("/api/users").json()["total"] == 1


def test_cannot_delete_or_disable_self(client):
    setup_super_admin(client)
    me = client.get("/api/auth/me").json()
    assert client.delete(f"/api/users/{me['id']}", headers=csrf_header(client)).status_code == 400
    assert client.post(f"/api/users/{me['id']}/disable", headers=csrf_header(client)).status_code == 400


def test_last_super_admin_protected(client):
    setup_super_admin(client)
    me = client.get("/api/auth/me").json()
    response = client.patch(
        f"/api/users/{me['id']}",
        json={"role": "ADMIN"},
        headers=csrf_header(client),
    )
    assert response.status_code == 400


def test_admin_cannot_manage_super_admin(client):
    setup_super_admin(client)
    created = create_user(client, "admin1", "ADMIN")
    assert created.status_code == 200
    super_id = client.get("/api/auth/me").json()["id"]
    logout(client)

    with TestClient(app) as admin_client:
        assert login(admin_client, "admin1").status_code == 200

        assert create_user(admin_client, "eviladmin", "SUPER_ADMIN").status_code == 403
        assert admin_client.patch(
            f"/api/users/{super_id}",
            json={"role": "VIEWER"},
            headers=csrf_header(admin_client),
        ).status_code == 403
        assert admin_client.post(
            f"/api/users/{super_id}/reset-password",
            json={},
            headers=csrf_header(admin_client),
        ).status_code == 403
        assert admin_client.delete(
            f"/api/users/{super_id}", headers=csrf_header(admin_client)
        ).status_code == 403

        listing = admin_client.get("/api/users").json()
        assert all(item["role"] != "SUPER_ADMIN" for item in listing["users"])
