"""Verifica a pausa da rotina com banco e perfil isolados."""

from datetime import date

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize("resume_on", [None, "2026-10-06"])
def test_pause_preserves_history_and_supports_early_resume(client: TestClient, monkeypatch, resume_on):
    from backend.app.routers import supplements

    today = date(2026, 10, 3)
    monkeypatch.setattr(supplements, "_routine_today", lambda _repo: today)
    item = client.post("/api/supplements", json={"name": "Item sintético", "dosage": "1 unidade"})
    assert item.status_code == 200
    item_id = item.json()["id"]
    endpoint = f"/api/supplements/{item_id}"
    for day in ("2026-10-02", "2026-10-03"):
        response = client.post("/api/supplements/toggle", json={"supplement_id": item_id, "date_ref": day})
        assert response.status_code == 200

    assert client.post(f"{endpoint}/pause", json={"resume_on": "2026-10-03"}).status_code == 422
    assert client.post(f"{endpoint}/pause", json={"resume_on": resume_on}).status_code == 200
    assert client.post(f"{endpoint}/pause", json={}).status_code == 409

    def state(day: str):
        response = client.get("/api/supplements", params={"date_ref": day})
        assert response.status_code == 200
        return response.json()[0]["routine_pause"]

    assert state("2026-10-02") is None
    pause = {"effective_on": "2026-10-03", "resume_on": resume_on}
    assert state("2026-10-03") == pause
    assert state("2026-10-05") == pause
    assert state("2026-10-06") == (None if resume_on else pause)

    # Rejeita uma marcação nova e também protege a que já existia antes da pausa.
    for day in ("2026-10-03", "2026-10-04"):
        assert client.post("/api/supplements/toggle", json={"supplement_id": item_id, "date_ref": day}).status_code == 409
    assert client.get("/api/supplements/logs/2026-10-03").json() == [item_id]
    assert client.get("/api/supplements/logs/2026-10-04").json() == []
    assert client.get("/api/supplements/logs/2026-10-02").json() == [item_id]

    today = date(2026, 10, 5)
    assert client.post(f"{endpoint}/resume").status_code == 200
    assert client.post(f"{endpoint}/resume").status_code == 409
    assert state("2026-10-04") == pause
    assert state("2026-10-05") is None
    assert client.post("/api/supplements/toggle", json={"supplement_id": item_id, "date_ref": "2026-10-05"}).status_code == 200
    assert client.get("/api/supplements/logs/2026-10-05").json() == [item_id]
    assert client.get("/api/supplements/logs/2026-10-02").json() == [item_id]

    logs = client.get("/api/supplements/audit-logs").json()
    assert [event["action_type"] for event in logs] == ["RETOMADO", "PAUSADO", "ADICIONADO"]
    assert logs[1]["routine_change"] == pause
    assert logs[0]["routine_change"]["effective_on"] == "2026-10-05"
    assert client.post("/api/supplements/99999/pause", json={}).status_code == 404
