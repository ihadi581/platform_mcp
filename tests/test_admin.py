from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import PASSWORD, create_user, csrf_header, login, logout, setup_super_admin


def test_roles_and_application_info(client):
    setup_super_admin(client)
    roles = client.get("/api/admin/roles")
    assert roles.status_code == 200
    data = roles.json()
    assert data["fixed_roles"] is True
    assert {role["role"] for role in data["roles"]} == {
        "SUPER_ADMIN",
        "ADMIN",
        "NETWORK_OPERATOR",
        "VIEWER",
    }
    super_role = next(role for role in data["roles"] if role["role"] == "SUPER_ADMIN")
    assert "settings.write" in super_role["permissions"]
    assert "sessions.revoke" in super_role["permissions"]

    info = client.get("/api/admin/application-info")
    assert info.status_code == 200
    assert info.json()["security"]["argon2id"] is True
    assert info.json()["security"]["csrf"] is True


def test_sessions_list_and_revoke(client):
    setup_super_admin(client)
    sessions = client.get("/api/admin/sessions")
    assert sessions.status_code == 200
    initial = sessions.json()["sessions"]
    assert any(item["current"] for item in initial)

    with TestClient(app) as second:
        assert login(second, "rootadmin", PASSWORD).status_code == 200
        current = client.get("/api/admin/sessions").json()["sessions"]
        other = next(item for item in current if not item["current"])
        revoke = client.delete(f"/api/admin/sessions/{other['id']}", headers=csrf_header(client))
        assert revoke.status_code == 200
        assert second.get("/api/auth/me").status_code == 401


def test_viewer_cannot_view_sessions(client):
    setup_super_admin(client)
    create_user(client, "viewer_sessions", "VIEWER")
    logout(client)
    with TestClient(app) as viewer:
        assert login(viewer, "viewer_sessions").status_code == 200
        assert viewer.get("/api/admin/sessions").status_code == 403
