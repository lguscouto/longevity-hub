from __future__ import annotations

import importlib
from fastapi.testclient import TestClient


def test_status_reads_latest_attempt_after_http_memory_or_restart(client: TestClient):
    from backend.app.config import get_db_path
    from backend.app.routers.metrics import _zepp_sync_state
    from longevidade.db.repository import LongevityRepository
    from longevidade.sync_lock import file_sync_lock
    from longevidade.sync_status import record_sync_contention, track_sync

    db = get_db_path()
    repo = LongevityRepository(db)
    repo.upsert_daily_metric({"date_ref": "2026-12-10", "steps": 1, "source": "Zepp"})
    with track_sync(repo, "http") as run:
        run.start("hevy")
        run.finish("hevy", {"status": "SUCESSO", "records_inserted": 1})
    _zepp_sync_state["last_sync"] = "2025-01-01T00:00:00+00:00"
    with file_sync_lock(db.parent / "sync.lock"):
        with track_sync(repo, "scheduled") as run:
            run.start("hevy")
            live = client.get("/api/sync/status?details=true").json()
            assert live["is_syncing"] is True and live["current_source"] == "hevy"
            record_sync_contention(db, "webhook")
            assert client.get("/api/sync/status").json()["last_attempt_status"] == "lock_busy"
            run.finish("hevy", {"status": "ERRO"})
            run.start("zepp")
            run.finish("zepp", {"status": "SUCESSO", "records_inserted": 0})

    after = client.get("/api/sync/status?details=true").json()
    assert after["last_status"] == after["last_attempt_status"] == "partial"
    assert after["last_sync"] != _zepp_sync_state["last_sync"]
    assert after["sources"]["hevy"]["status"] == "error"
    assert after["sources"]["hevy"]["recovery"] == "retry"
    assert after["sources"]["hevy"]["last_success"] is not None
    assert after["sources"]["zepp"]["status"] == "no_new_data"
    assert after["sources"]["zepp"]["latest_data"] == "2026-12-10"

    repo.log_pipeline_run("SyncState:run", 0, "running", "scheduled")
    repo.log_pipeline_run("SyncState:google_health", 0, "running", "scheduled")
    after_interrupt = client.get("/api/sync/status?details=true").json()
    assert after_interrupt["is_syncing"] is False
    assert after_interrupt["last_attempt_status"] == "interrupted"
    assert after_interrupt["sources"]["google_health"]["recovery"] == "retry"


def test_sync_all_sucesso_com_zepp_google_e_hevy(client: TestClient, monkeypatch):
    """O endpoint unificado /api/sync/all deve sincronizar Zepp, Google Health e Hevy."""
    metrics = importlib.import_module("backend.app.routers.metrics")

    monkeypatch.setattr(
        metrics,
        "import_zepp_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "summary": "Importação Zepp concluída.",
            "records_inserted": 12,
            "data_covered_until": "2026-10-06 08:00:00",
        },
    )
    monkeypatch.setattr(
        metrics,
        "import_google_health_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "records_inserted": 5,
        },
    )

    hevy_client_mod = importlib.import_module("longevidade.ingestion.hevy_client")
    monkeypatch.setattr(
        hevy_client_mod.HevyCredentials,
        "get_api_key",
        lambda *args, **kwargs: "test-api-key-12345",
    )
    monkeypatch.setattr(
        hevy_client_mod,
        "sync_hevy_workouts",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "records_inserted": 3,
            "records_updated": 0,
            "summary": "3 treinos inseridos.",
        },
    )

    response = client.post("/api/sync/all")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["total_sources"] == 3
    assert data["zepp_records_imported"] == 12
    assert data["google_health_records_imported"] == 5
    assert data["hevy_records_imported"] == 3
    assert data["data_covered_until"] == "2026-10-06 08:00:00"
    progress = client.get("/api/sync/status").json()
    assert progress["current_source"] is None
    assert progress["source_statuses"] == {
        "zepp": "completed",
        "google_health": "completed",
        "hevy": "completed",
    }


def test_sync_all_sem_chave_hevy_pula_com_elegancia(client: TestClient, monkeypatch):
    """Quando o Hevy não estiver configurado, deve ser ignorado sem falhar a sincronização."""
    metrics = importlib.import_module("backend.app.routers.metrics")

    monkeypatch.setattr(
        metrics,
        "import_zepp_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "summary": "Importação Zepp concluída.",
            "records_inserted": 8,
        },
    )
    monkeypatch.setattr(
        metrics,
        "import_google_health_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "records_inserted": 2,
        },
    )

    hevy_client_mod = importlib.import_module("longevidade.ingestion.hevy_client")
    monkeypatch.setattr(hevy_client_mod.HevyCredentials, "get_api_key", lambda: None)

    response = client.post("/api/sync/all")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["total_sources"] == 3
    assert data["zepp_records_imported"] == 8
    assert data["google_health_records_imported"] == 2
    assert data["hevy_records_imported"] == 0
    assert data["hevy"]["status"] == "skipped"


def test_sync_all_reports_partial_and_sanitizes_provider_failure(client: TestClient, monkeypatch):
    metrics = importlib.import_module('backend.app.routers.metrics')
    monkeypatch.setattr(metrics, 'import_zepp_data', lambda *a, **k: {'status': 'SUCESSO', 'records_inserted': 1})
    monkeypatch.setattr(metrics, 'import_google_health_data', lambda *a, **k: {'status': 'SUCESSO', 'records_inserted': 0})
    hevy = importlib.import_module('longevidade.ingestion.hevy_client')
    monkeypatch.setattr(hevy.HevyCredentials, 'get_api_key', lambda *a, **k: 'test-key')
    def fail(*args, **kwargs):
        raise RuntimeError('secret-do-not-display')
    monkeypatch.setattr(hevy, 'sync_hevy_workouts', fail)
    response = client.post('/api/sync/all')
    assert response.status_code == 200
    assert response.json()['status'] == 'partial'
    assert 'secret-do-not-display' not in response.text
    assert client.get('/api/metrics/sync/status').json()['last_status'] == 'partial'


def test_sync_all_falha_zepp_retorna_502(client: TestClient, monkeypatch):
    """Se a coleta Zepp falhar, o endpoint deve retornar 502 e não mascarar erro."""
    metrics = importlib.import_module("backend.app.routers.metrics")

    monkeypatch.setattr(
        metrics,
        "import_zepp_data",
        lambda *_args, **_kwargs: {
            "status": "ERRO",
            "summary": "segredo-simulado-do-provedor",
            "records_inserted": 0,
        },
    )

    response = client.post("/api/sync/all")

    assert response.status_code == 502
    assert response.json() == {"detail": "Não foi possível atualizar os dados do Zepp."}


def test_metrics_sync_all_alias_endpoint(client: TestClient, monkeypatch):
    """O endpoint /api/metrics/sync/all deve funcionar como rota de primeiro nível do router."""
    metrics = importlib.import_module("backend.app.routers.metrics")

    monkeypatch.setattr(
        metrics,
        "import_zepp_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "records_inserted": 1,
        },
    )
    monkeypatch.setattr(
        metrics,
        "import_google_health_data",
        lambda *_args, **_kwargs: {
            "status": "SUCESSO",
            "records_inserted": 0,
        },
    )

    hevy_client_mod = importlib.import_module("longevidade.ingestion.hevy_client")
    monkeypatch.setattr(hevy_client_mod.HevyCredentials, "get_api_key", lambda: None)

    response = client.post("/api/metrics/sync/all")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
