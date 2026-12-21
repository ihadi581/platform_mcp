from app.services.tool_registry import sanitize_args
from tests.conftest import create_user, csrf_header, login, logout, setup_super_admin


def test_tool_list_is_filtered_by_role(client):
    setup_super_admin(client)
    # GET requests are authenticated but do not require a CSRF header.
    assert client.get("/api/tools").status_code == 200
    specs = client.get("/api/tools", headers=csrf_header(client)).json()["tools"]
    assert len(specs) == 20
    names = {spec["name"] for spec in specs}
    assert "get_bp" in names and "deploy" in names
    deploy = next(spec for spec in specs if spec["name"] == "deploy")
    assert deploy["allowed"] is True

    create_user(client, "viewertools", "VIEWER")
    logout(client)
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as viewer:
        assert login(viewer, "viewertools").status_code == 200
        viewer_specs = viewer.get("/api/tools", headers=csrf_header(viewer)).json()["tools"]
        by_name = {spec["name"]: spec for spec in viewer_specs}
        assert by_name["get_bp"]["allowed"] is True
        assert by_name["deploy"]["allowed"] is False
        actions = by_name["p2p_link"]
        assert "get" in actions["allowed_actions"]
        assert "create" not in actions["allowed_actions"]


def test_tool_execution_returns_result(client, monkeypatch):
    setup_super_admin(client)
    from app.services import mcp_gateway

    monkeypatch.setattr(mcp_gateway, "execute_tool", lambda name, args: f"executed:{name}")
    response = client.post(
        "/api/tools/get_bp",
        json={"args": {}},
        headers=csrf_header(client),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["result"] == "executed:get_bp"


def test_tool_argument_validation(client):
    setup_super_admin(client)
    bad = client.post(
        "/api/tools/get_bp",
        json={"args": {"not_a_real_arg": 1}},
        headers=csrf_header(client),
    )
    assert bad.status_code == 400
    assert "Unknown argument" in bad.json()["detail"]


def test_sensitive_arguments_are_redacted():
    safe = sanitize_args({"username": "admin", "password": "secret", "api_key": "k", "confirm": True})
    assert safe["password"] == "***"
    assert safe["api_key"] == "***"
    assert safe["username"] == "admin"


def test_deploy_denied_for_admin_and_viewer(client):
    setup_super_admin(client)
    create_user(client, "admin_tools", "ADMIN")
    create_user(client, "viewer_tools", "VIEWER")
    logout(client)

    from fastapi.testclient import TestClient
    from app.main import app

    for username in ["admin_tools", "viewer_tools"]:
        with TestClient(app) as c:
            assert login(c, username).status_code == 200
            response = c.post(
                "/api/tools/deploy",
                json={"args": {"description": "x", "staging_version": 1}},
                headers=csrf_header(c),
            )
            assert response.status_code == 403, username
