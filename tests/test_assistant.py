from app.db import SessionLocal
from app.services.settings_store import save_ai_settings
from tests.conftest import csrf_header, setup_super_admin


def test_assistant_fallback_without_provider(client, fake_apstra):
    setup_super_admin(client)
    status = client.get("/api/assistant/status").json()
    assert status["provider_configured"] is False

    response = client.post(
        "/api/assistant/chat",
        json={
            "blueprint_id": "bp1",
            "messages": [{"role": "user", "content": "What is the network health?"}],
        },
        headers=csrf_header(client),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "fallback"
    assert "Blueprint: Fabric A" in body["reply"]
    assert "Devices: 3 total" in body["reply"]


def test_assistant_uses_configured_provider(client, fake_apstra, monkeypatch):
    setup_super_admin(client)
    db = SessionLocal()
    try:
        save_ai_settings(
            db,
            {"provider": "openai-compatible", "base_url": "https://ai.example/v1", "model": "test-model", "api_key": "secret-key"},
            updated_by=None,
        )
    finally:
        db.close()

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "The fabric looks healthy."}}]}

    from app.services import assistant_service

    monkeypatch.setattr(assistant_service.httpx, "post", lambda *args, **kwargs: FakeResponse())

    response = client.post(
        "/api/assistant/chat",
        json={
            "blueprint_id": "bp1",
            "messages": [{"role": "user", "content": "Summarize this blueprint."}],
        },
        headers=csrf_header(client),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "ai"
    assert body["reply"] == "The fabric looks healthy."


def test_assistant_falls_back_on_provider_error(client, fake_apstra, monkeypatch):
    setup_super_admin(client)
    db = SessionLocal()
    try:
        save_ai_settings(
            db,
            {"provider": "openai-compatible", "base_url": "https://ai.example/v1", "model": "test-model", "api_key": ""},
            updated_by=None,
        )
    finally:
        db.close()

    from app.services import assistant_service

    def fail(*args, **kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(assistant_service.httpx, "post", fail)

    response = client.post(
        "/api/assistant/chat",
        json={"messages": [{"role": "user", "content": "Status?"}]},
        headers=csrf_header(client),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "fallback"
    assert "provider request failed" in body["warning"].lower()
