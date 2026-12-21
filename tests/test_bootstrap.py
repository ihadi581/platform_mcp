from fastapi.testclient import TestClient

from app.config import get_settings
from app.db import SessionLocal
from app.main import app, bootstrap_from_env
from app.models import User
from tests.conftest import PASSWORD, login, pre_csrf, setup_super_admin


def test_setup_status_and_first_admin(client):
    status = client.get("/api/setup/status")
    assert status.status_code == 200
    assert status.json()["required"] is True
    assert status.json()["csrf_token"]

    setup_super_admin(client)
    assert client.get("/api/setup/status").json()["required"] is False


def test_weak_bootstrap_password_rejected(client):
    token = pre_csrf(client)
    response = client.post(
        "/api/setup",
        json={
            "full_name": "Weak Admin",
            "username": "weakadmin",
            "email": "weak@example.com",
            "password": "password",
        },
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 400


def test_setup_cannot_run_twice(client):
    setup_super_admin(client)
    token = pre_csrf(client)
    response = client.post(
        "/api/setup",
        json={
            "full_name": "Second Admin",
            "username": "secondadmin",
            "email": "second@example.com",
            "password": PASSWORD,
        },
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 403


def test_user_database_persists_across_app_restart(client):
    setup_super_admin(client)
    # Simulate a container/app restart with the same persistent SQLite file.
    with TestClient(app) as restarted:
        response = login(restarted, "rootadmin")
        assert response.status_code == 200


def test_env_bootstrap_creates_super_admin(client):
    settings = get_settings()
    original = (
        settings.bootstrap_admin_username,
        settings.bootstrap_admin_email,
        settings.bootstrap_admin_password,
        settings.bootstrap_admin_full_name,
    )
    try:
        settings.bootstrap_admin_username = "envadmin"
        settings.bootstrap_admin_email = "envadmin@example.com"
        settings.bootstrap_admin_password = "Zx9-Quartz!Mango#44"
        settings.bootstrap_admin_full_name = "Env Administrator"
        bootstrap_from_env()

        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == "envadmin").one()
            assert user.role == "SUPER_ADMIN"
        finally:
            db.close()

        with TestClient(app) as c:
            assert login(c, "envadmin", "Zx9-Quartz!Mango#44").status_code == 200
    finally:
        (
            settings.bootstrap_admin_username,
            settings.bootstrap_admin_email,
            settings.bootstrap_admin_password,
            settings.bootstrap_admin_full_name,
        ) = original
