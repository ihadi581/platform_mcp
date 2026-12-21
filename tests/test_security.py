from fastapi.testclient import TestClient

from app.main import app
from app.security.passwords import validate_password_policy
from tests.conftest import (
    PASSWORD,
    create_user,
    csrf_header,
    login,
    logout,
    pre_csrf,
    setup_super_admin,
)


def test_login_requires_pre_auth_csrf(client):
    setup_super_admin(client)
    logout(client)
    response = client.post(
        "/api/auth/login",
        json={"username_or_email": "rootadmin", "password": PASSWORD, "remember_me": False},
        headers={"X-CSRF-Token": "definitely-wrong"},
    )
    assert response.status_code == 403


def test_state_changing_request_requires_session_csrf(client):
    setup_super_admin(client)
    response = client.post(
        "/api/users",
        json={
            "full_name": "No CSRF",
            "username": "nocsrf",
            "email": "nocsrf@example.com",
            "password": PASSWORD,
            "role": "VIEWER",
        },
    )
    assert response.status_code == 403

    wrong = client.post(
        "/api/users",
        json={
            "full_name": "No CSRF",
            "username": "nocsrf",
            "email": "nocsrf@example.com",
            "password": PASSWORD,
            "role": "VIEWER",
        },
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert wrong.status_code == 403


def test_login_rate_limiting(client):
    setup_super_admin(client)
    logout(client)

    for _ in range(3):
        response = login(client, "rootadmin", "Bad-Password!123")
        assert response.status_code == 401

    locked = login(client, "rootadmin", "Bad-Password!123")
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers


def test_successful_login_resets_failure_counter(client):
    setup_super_admin(client)
    logout(client)
    for _ in range(2):
        assert login(client, "rootadmin", "Bad-Password!123").status_code == 401
    assert login(client, "rootadmin", PASSWORD).status_code == 200


def test_session_cookie_attributes(client):
    setup_super_admin(client)
    logout(client)
    response = login(client, "rootadmin")
    assert response.status_code == 200

    set_cookie = response.headers.get("set-cookie", "")
    assert "apstra_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie
    assert "Secure" not in set_cookie  # test environment disables Secure

    assert client.cookies.get("apstra_csrf")
    assert client.cookies.get("apstra_session")


def test_audit_trail_records_login_events(client):
    setup_super_admin(client)
    logout(client)

    with TestClient(app) as failed_client:
        login(failed_client, "rootadmin", "Bad-Password!123")

    assert login(client, "rootadmin").status_code == 200
    audit = client.get("/api/audit", params={"page_size": 200})
    assert audit.status_code == 200
    events = {entry["event"] for entry in audit.json()["entries"]}
    assert {"setup", "logout", "login_failure", "login_success"} <= events


def test_response_never_contains_password_hash(client):
    setup_super_admin(client)
    create_user(client, "hashcheck", "VIEWER")
    for path in ["/api/auth/me", "/api/users"]:
        response = client.get(path)
        assert response.status_code == 200
        assert "password_hash" not in response.text
        assert "$argon2" not in response.text


def test_password_policy_rejects_weak_and_identity_passwords():
    assert validate_password_policy("short")
    assert validate_password_policy("alllowercase123!")
    assert validate_password_policy("NoSymbols1234")
    assert validate_password_policy("Strong-Passw0rd!42", username="strong")
    assert validate_password_policy("Root-Str0ng!42", username="rootadmin") == []


def test_operator_cannot_change_settings(client):
    setup_super_admin(client)
    create_user(client, "opsec", "NETWORK_OPERATOR")
    logout(client)
    with TestClient(app) as operator:
        assert login(operator, "opsec").status_code == 200
        response = operator.get("/api/settings/apstra")
        assert response.status_code == 403
        response = operator.put(
            "/api/settings/apstra",
            json={"server": "x", "port": 443, "username": "u"},
            headers=csrf_header(operator),
        )
        assert response.status_code == 403
