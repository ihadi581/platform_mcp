from fastapi.testclient import TestClient

from app.main import app
from app.security.rbac import Role, can_execute_tool, has_permission, Permission
from tests.conftest import create_user, csrf_header, login, logout, setup_super_admin


def test_unauthenticated_api_access_denied(client):
    for path in ["/api/auth/me", "/api/users", "/api/tools", "/api/audit", "/api/settings/apstra"]:
        response = client.get(path)
        assert response.status_code == 401, path


def test_viewer_cannot_execute_write_operations(client, monkeypatch):
    setup_super_admin(client)
    create_user(client, "viewer_rbac", "VIEWER")
    logout(client)

    from app.services import mcp_gateway

    monkeypatch.setattr(mcp_gateway, "execute_tool", lambda name, args: f"{name}-ok")

    with TestClient(app) as viewer:
        assert login(viewer, "viewer_rbac").status_code == 200
        read = viewer.post("/api/tools/get_bp", json={"args": {}}, headers=csrf_header(viewer))
        assert read.status_code == 200
        response = viewer.post(
            "/api/tools/delete_blueprint",
            json={"args": {"blueprint_id": "x"}},
            headers=csrf_header(viewer),
        )
        assert response.status_code == 403

        deploy = viewer.post(
            "/api/tools/deploy",
            json={"args": {"description": "x", "staging_version": 1}},
            headers=csrf_header(viewer),
        )
        assert deploy.status_code == 403

        specs = viewer.get("/api/tools", headers=csrf_header(viewer)).json()["tools"]
        by_name = {spec["name"]: spec for spec in specs}
        assert by_name["get_bp"]["allowed"] is True
        assert by_name["delete_blueprint"]["allowed"] is False
        assert by_name["deploy"]["allowed"] is False


def test_operator_permissions_enforced(client, monkeypatch):
    setup_super_admin(client)
    create_user(client, "operator_rbac", "NETWORK_OPERATOR")
    logout(client)

    from app.services import mcp_gateway

    monkeypatch.setattr(mcp_gateway, "execute_tool", lambda name, args: f"{name}-ok")

    with TestClient(app) as operator:
        assert login(operator, "operator_rbac").status_code == 200

        read = operator.post("/api/tools/get_bp", json={"args": {}}, headers=csrf_header(operator))
        assert read.status_code == 200

        deploy = operator.post(
            "/api/tools/deploy",
            json={"args": {"description": "x", "staging_version": 1}},
            headers=csrf_header(operator),
        )
        assert deploy.status_code == 403

        delete_bp = operator.post(
            "/api/tools/delete_blueprint",
            json={"args": {"blueprint_id": "x"}},
            headers=csrf_header(operator),
        )
        assert delete_bp.status_code == 403

        users = operator.get("/api/users")
        assert users.status_code == 403


def test_admin_cannot_deploy_or_change_settings(client, monkeypatch):
    setup_super_admin(client)
    create_user(client, "admin_rbac", "ADMIN")
    logout(client)

    from app.services import mcp_gateway

    monkeypatch.setattr(mcp_gateway, "execute_tool", lambda name, args: f"{name}-ok")

    with TestClient(app) as admin:
        assert login(admin, "admin_rbac").status_code == 200

        deploy = admin.post(
            "/api/tools/deploy",
            json={"args": {"description": "x", "staging_version": 1}},
            headers=csrf_header(admin),
        )
        assert deploy.status_code == 403

        settings_update = admin.put(
            "/api/settings/apstra",
            json={"server": "10.0.0.1", "port": 443, "username": "admin"},
            headers=csrf_header(admin),
        )
        assert settings_update.status_code == 403

        audit = admin.get("/api/audit")
        assert audit.status_code == 200


def test_permission_matrix_helpers():
    assert has_permission(Role.SUPER_ADMIN, Permission.SETTINGS_WRITE)
    assert not has_permission(Role.ADMIN, Permission.SETTINGS_WRITE)
    assert not has_permission(Role.NETWORK_OPERATOR, Permission.USERS_READ)
    assert not has_permission(Role.VIEWER, Permission.TOOLS_WRITE)

    assert can_execute_tool(Role.VIEWER, "get_bp", None)
    assert not can_execute_tool(Role.VIEWER, "delete_blueprint", None)
    assert not can_execute_tool(Role.VIEWER, "deploy", None)

    assert can_execute_tool(Role.NETWORK_OPERATOR, "p2p_link", "create")
    assert not can_execute_tool(Role.NETWORK_OPERATOR, "delete_blueprint", None)
    assert not can_execute_tool(Role.NETWORK_OPERATOR, "onboard_device_system_agent", None)
    assert not can_execute_tool(Role.NETWORK_OPERATOR, "config_template", "delete")

    assert can_execute_tool(Role.ADMIN, "onboard_device_system_agent", None)
    assert not can_execute_tool(Role.ADMIN, "deploy", None)
    assert can_execute_tool(Role.SUPER_ADMIN, "deploy", None)
