import os
import tempfile

_TEST_DB = os.path.join(tempfile.mkdtemp(prefix="apstra-test-"), "test.db")

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_TEST_DB}")
os.environ.setdefault("APP_SECRET_KEY", "test-secret-key-not-for-production")
os.environ.setdefault("LOGIN_MAX_FAILURES", "3")
os.environ.setdefault("LOGIN_FAILURE_WINDOW_MINUTES", "15")
os.environ.setdefault("LOGIN_LOCKOUT_MINUTES", "15")
os.environ.setdefault("PASSWORD_MIN_LENGTH", "12")
os.environ.pop("BOOTSTRAP_ADMIN_USERNAME", None)
os.environ.pop("BOOTSTRAP_ADMIN_PASSWORD", None)
os.environ.pop("BOOTSTRAP_ADMIN_EMAIL", None)

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app
from app.services.cache import apstra_cache

PASSWORD = "Str0ng-Passw0rd!42"


@pytest.fixture(autouse=True)
def clean_database():
    apstra_cache.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def csrf_header(client: TestClient) -> dict:
    return {"X-CSRF-Token": client.cookies.get("apstra_csrf")}


def pre_csrf(client: TestClient) -> str:
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def setup_super_admin(
    client: TestClient,
    username: str = "rootadmin",
    email: str = "rootadmin@example.com",
    password: str = PASSWORD,
) -> dict:
    token = pre_csrf(client)
    response = client.post(
        "/api/setup",
        json={
            "full_name": "Root Administrator",
            "username": username,
            "email": email,
            "password": password,
        },
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200, response.text
    return response.json()


def login(client: TestClient, username: str, password: str = PASSWORD, remember: bool = False):
    token = pre_csrf(client)
    return client.post(
        "/api/auth/login",
        json={"username_or_email": username, "password": password, "remember_me": remember},
        headers={"X-CSRF-Token": token},
    )


def create_user(
    client: TestClient,
    username: str,
    role: str,
    full_name: str = "Test User",
    email: str | None = None,
    password: str = PASSWORD,
):
    response = client.post(
        "/api/users",
        json={
            "full_name": full_name,
            "username": username,
            "email": email or f"{username}@example.com",
            "password": password,
            "role": role,
        },
        headers=csrf_header(client),
    )
    return response


def logout(client: TestClient):
    return client.post("/api/auth/logout", headers=csrf_header(client))


import json as _json


def _ok(data, message="OK"):
    return f"✅ {message}\n\n{_json.dumps(data)}"


@pytest.fixture()
def fake_apstra(monkeypatch):
    from app.services import mcp_gateway
    from app.services.cache import apstra_cache
    from app.db import SessionLocal
    from app.services.settings_store import save_apstra_settings

    calls = []
    db = SessionLocal()
    try:
        save_apstra_settings(
            db,
            {
                "server": "apstra.test",
                "port": 443,
                "username": "admin",
                "password": "test-password",
                "verify_tls": False,
            },
            updated_by=None,
        )
    finally:
        db.close()

    blueprint_table = (
        "✅ Retrieved 2 blueprints\n\n"
        + _json.dumps(
            "| ID | Label | Status |\n|---|---|---|\n"
            "| bp1 | Fabric A | active |\n"
            "| bp2 | Fabric B | staging |\n"
        )
    )
    devices = {
        "items": [
            {"id": "sys1", "hostname": "spine1", "management_ip": "10.0.0.1", "status": "connected", "role": "spine", "tags": ["spine"]},
            {"id": "sys2", "hostname": "leaf1", "management_ip": "10.0.0.2", "status": "connected", "role": "leaf", "tags": ["leaf"]},
            {"id": "sys3", "hostname": "leaf2", "management_ip": "10.0.0.3", "status": "disconnected", "role": "leaf", "tags": ["leaf"]},
        ]
    }
    anomalies = {
        "items": [
            {"id": "an1", "severity": "critical", "description": "BGP session down", "system": {"hostname": "leaf2"}, "status": "active"},
        ]
    }
    p2p = {
        "items": [
            {
                "id": "link1",
                "label": "spine1_to_leaf1",
                "status": "up",
                "endpoints": [
                    {"system": {"id": "sys1", "hostname": "spine1"}, "interface": {"if_name": "xe-0/0/0"}},
                    {"system": {"id": "sys2", "hostname": "leaf1"}, "interface": {"if_name": "xe-0/0/0"}},
                ],
            }
        ]
    }
    aggregate = {
        "items": [
            {
                "id": "agg1",
                "label": "leaf1_to_leaf2",
                "status": "up",
                "endpoints": [
                    {"system": {"id": "sys2", "hostname": "leaf1"}, "interface": {"if_name": "ae1"}},
                    {"system": {"id": "sys3", "hostname": "leaf2"}, "interface": {"if_name": "ae1"}},
                ],
            }
        ]
    }

    def execute(name, args):
        calls.append({"tool": name, "args": args})
        action = (args or {}).get("action")
        if name == "get_bp":
            return blueprint_table
        if name == "get_system_info":
            return _ok(devices)
        if name == "freefrom_generic_system":
            return _ok({"items": []})
        if name == "get_anomalies":
            return _ok(anomalies)
        if name == "p2p_link" and action == "get":
            return _ok(p2p)
        if name == "aggregate_link" and action == "get":
            return _ok(aggregate)
        if name == "list_global_device_profiles":
            return _ok({"items": [{"id": "dp1", "label": "Juniper_vQFX"}]})
        if name == "config_template" and action == "list":
            return _ok({"items": [{"label": "junos.jinja", "tags": ["jinja2"]}]})
        if name == "config_template" and action == "get":
            return _ok({"label": (args or {}).get("label"), "text": "set system host-name {{ hostname }}"})
        if name in ("resource_global_pool", "resource_group", "resource_group_allocation", "resource_generator", "ra_resources") and action == "get":
            return _ok({"items": [{"id": "r1", "label": "resource-1"}]})
        if name == "deploy":
            return _ok({"deployment_id": "deploy-1"}, "Deployment successful")
        return _ok({}, f"{name} completed")

    monkeypatch.setattr(mcp_gateway, "execute_tool", execute)
    apstra_cache.clear()
    return calls
