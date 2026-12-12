import json
from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from longevidade.ai import review
from longevidade.ai.secrets_store import MemorySecretsStore


def test_ai_preview_is_read_only_and_changed_context_requires_new_review(client: TestClient, monkeypatch):
    from backend.app.config import get_db_path
    from backend.app.routers import ai
    from longevidade.db.repository import LongevityRepository

    repo = LongevityRepository(get_db_path())
    with repo._get_connection() as conn:
        before = list(conn.iterdump())
    preview = client.post('/api/ai/context-preview', json={'action': 'chat', 'prompt': 'Pergunta sintética'})
    assert preview.status_code == 200 and preview.headers['cache-control'] == 'no-store'
    assert preview.json()['context'] and preview.json()['provider']
    with repo._get_connection() as conn:
        assert list(conn.iterdump()) == before
    repo.upsert_user_profile({'height_cm': 171})
    called = []
    monkeypatch.setattr(ai, '_require_provider_secret', lambda *_: 'test-only')
    monkeypatch.setattr(ai, 'generate_llm_response', lambda **_: called.append(True) or ('resposta sintética', None))
    response = client.post('/api/ai/chat', json={'prompt': 'Pergunta sintética', 'review_hash': preview.json()['review_hash']})
    assert response.status_code == 409
    assert not called


@pytest.mark.parametrize(("action", "path", "body"), [
    ("chat", "/api/ai/chat", {"prompt": "pergunta-sintetica-privada"}),
    ("analysis", "/api/ai/generate-insights", {"time_window": "7d"}),
    ("supplements", "/api/ai/analyze-supplements", {"date_ref": "2026-08-10"}),
    ("supplements", "/api/supplements/analyze-ai", {"date_ref": "2026-08-10"}),
    ("synthesis", "/api/context/explain/synthesize", {"metric": "rhr_bpm", "date_ref": "2026-08-10"}),
])
def test_external_ai_requires_fresh_matching_review_and_minimizes_history(client, monkeypatch, action, path, body):
    from backend.app.routers import ai

    clock = 1_000
    monkeypatch.setattr(review, "monotonic", lambda: clock)
    store = MemorySecretsStore()
    store.set("openrouter", "synthetic-key")
    monkeypatch.setattr(ai, "get_ai_secrets_store", lambda: store)
    echo = "resposta-sintetica-privada"
    provider = Mock(return_value=(json.dumps({"summary": echo, "insights": [
        {"category": "geral", "headline": echo, "insight_text": echo, "actionable_steps": echo},
    ]}), None))
    monkeypatch.setattr(ai, "generate_llm_response", provider)
    if action == "synthesis":
        assert client.post("/api/metrics", json={"date_ref": body["date_ref"], "rhr_bpm": 66}).status_code == 200

    def preview(which=action, payload=body):
        response = client.post("/api/ai/context-preview", json={"action": which, **payload})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        return response.json()

    assert client.post(path, json=body).status_code == 409
    assert client.post(path, json={**body, "review_hash": "1000." + "a" * 64}).status_code == 409
    other_action = "analysis" if action == "chat" else "chat"
    assert client.post(path, json={**body, "review_hash": preview(other_action, {})["review_hash"]}).status_code == 409

    expired = preview()
    clock += review.REVIEW_TTL_SECONDS
    assert client.post(path, json={**body, "review_hash": expired["review_hash"]}).status_code == 409

    stale = preview()
    assert client.post("/api/ai/settings", json={"selected_model": "synthetic-model"}).status_code == 200
    assert client.post(path, json={**body, "review_hash": stale["review_hash"]}).status_code == 409
    provider.assert_not_called()
    assert client.get("/api/ai/history").json() == []
    assert client.get("/api/ai/reports").json() == []

    accepted = preview()
    response = client.post(path, json={**body, "review_hash": accepted["review_hash"]})
    assert response.status_code == 200
    assert echo in response.text
    provider.assert_called_once_with(
        provider=accepted["provider"], model=accepted["model"], api_key="synthetic-key",
        system_prompt=accepted["system_prompt"], user_prompt=accepted["user_prompt"],
    )
    if action == "analysis":
        saved = client.get(f"/api/ai/reports/{response.json()['id']}").json()
        assert saved["result"]["insights"] == []
        assert echo not in json.dumps(saved)
    else:
        saved, = client.get("/api/ai/history").json()
        assert saved["user_prompt"] is None
        assert saved["insight_text"] == ""
        assert "pergunta-sintetica-privada" not in saved["headline"]


def test_full_chat_retains_content_and_provider_errors_are_sanitized(client, monkeypatch):
    from backend.app.routers import ai

    store = MemorySecretsStore()
    store.set("openrouter", "synthetic-key")
    monkeypatch.setattr(ai, "get_ai_secrets_store", lambda: store)
    provider = Mock(side_effect=[(None, "dado-privado-no-erro"), ("resposta sintetica", None)])
    monkeypatch.setattr(ai, "generate_llm_response", provider)
    assert client.post("/api/ai/settings", json={"privacy_mode": "full"}).status_code == 200
    body = {"prompt": "pergunta sintetica"}
    payload = client.post("/api/ai/context-preview", json={"action": "chat", **body}).json()
    body["review_hash"] = payload["review_hash"]
    error = client.post("/api/ai/chat", json=body)
    assert error.status_code == 502
    assert "dado-privado-no-erro" not in error.text
    assert client.get("/api/ai/history").json() == []

    assert client.post("/api/ai/chat", json=body).status_code == 200
    saved, = client.get("/api/ai/history").json()
    assert saved["user_prompt"] == "pergunta sintetica"
    assert saved["insight_text"] == "resposta sintetica"
