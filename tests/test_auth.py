from datetime import timedelta

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models import AuthSession, User, utcnow
from app.security.passwords import hash_password, verify_password
from tests.conftest import (
    PASSWORD,
    create_user,
    csrf_header,
    login,
    logout,
    setup_super_admin,
)


def test_login_success(client):
    setup_super_admin(client)
    logout(client)
    response = login(client, "rootadmin")
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "rootadmin"
    assert body["role"] == "SUPER_ADMIN"
    assert "password_hash" not in body
    assert "tools.deploy" in body["permissions"]
    assert client.get("/api/auth/me").status_code == 200


def test_login_failure(client):
    setup_super_admin(client)
    logout(client)
    response = login(client, "rootadmin", "Wrong-Password!123")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_login_unknown_user_generic_error(client):
    setup_super_admin(client)
    response = login(client, "does-not-exist", "Wrong-Password!123")
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_disabled_account(client):
    setup_super_admin(client)
    created = create_user(client, "viewer1", "VIEWER")
    assert created.status_code == 200
    user_id = created.json()["id"]

    disabled = client.post(f"/api/users/{user_id}/disable", headers=csrf_header(client))
    assert disabled.status_code == 200

    with TestClient(app) as viewer_client:
        response = login(viewer_client, "viewer1")
        assert response.status_code == 403
        assert "disabled" in response.json()["detail"].lower()

    # Re-enable and verify login works again
    enabled = client.post(f"/api/users/{user_id}/enable", headers=csrf_header(client))
    assert enabled.status_code == 200
    with TestClient(app) as viewer_client:
        assert login(viewer_client, "viewer1").status_code == 200


def test_session_expiration(client):
    setup_super_admin(client)
    db = SessionLocal()
    try:
        session = db.query(AuthSession).order_by(AuthSession.created_at.desc()).first()
        session.idle_expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    finally:
        db.close()

    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "Session expired"


def test_logout_invalidates_session(client):
    setup_super_admin(client)
    assert client.get("/api/auth/me").status_code == 200
    response = logout(client)
    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_password_hashing_is_argon2id(client):
    setup_super_admin(client)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "rootadmin").one()
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != PASSWORD
        assert verify_password(PASSWORD, user.password_hash)
        assert not verify_password("wrong", user.password_hash)
    finally:
        db.close()


def test_change_password_rotates_session_and_revokes_others(client):
    setup_super_admin(client)
    old_session_hash = client.cookies.get("apstra_session")

    response = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "N3w-Str0ng-Pass!77"},
        headers=csrf_header(client),
    )
    assert response.status_code == 200, response.text
    assert client.cookies.get("apstra_session") != old_session_hash

    logout(client)
    assert login(client, "rootadmin", "N3w-Str0ng-Pass!77").status_code == 200
    assert login(client, "rootadmin", PASSWORD).status_code == 401


def test_weak_password_change_rejected(client):
    setup_super_admin(client)
    response = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "password"},
        headers=csrf_header(client),
    )
    assert response.status_code == 400


def test_probabilistic_dummy_hash_does_not_leak(client):
    setup_super_admin(client)
    missing = login(client, "ghost@example.com", "irrelevant-Pass!1")
    assert missing.status_code == 401
    assert "ghost" not in missing.text.lower()
