from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from backend.app.config import get_db_path
from longevidade.context.safe_reconcile import needs_timeline_reconcile, reconcile_with_backup
from longevidade.context.service import get_timeline_service
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.sync_lock import SyncLockTimeoutError, file_sync_lock, read_sync_lock_owner
from longevidade.sync_logging import append_sync_log, read_sync_log_entries, resolve_sync_log_path


def test_sync_logging_sanitizes_secrets_and_supports_filters(tmp_path: Path):
    db_path = tmp_path / "synthetic.sqlite3"
    log_path = resolve_sync_log_path(db_path)

    # Linha legada do agendador contendo caminho local
    log_path.write_text(
        "[2026-12-15 07:00:03] [INFO] ============================================================\n"
        "[2026-12-15 07:00:04] [INFO] Iniciando Sincronização Agendada (E:\\secreto\\local\\db.sqlite3)\n"
        "[2026-12-15 07:05:36] [INFO] Zepp finalizado: status=SUCESSO, inseridos=3.\n",
        encoding="utf-8",
    )

    append_sync_log(
        db_path,
        "ERROR",
        origin="http",
        source="zepp",
        event="source_failed",
        status="error",
        duration_s=12.34,
        error_type="ZeppCloudFetchError",
        message="Falha Bearer abcdef1234567890 token em 192.168.1.50 access_token=segredo123 /c:/privado/file.json",
    )
    append_sync_log(
        db_path,
        "WARNING",
        origin="http",
        source="lock",
        event="lock_busy",
        status="lock_busy",
        message="Lock ocupado (reconciliação/backup de inicialização).",
    )

    all_entries = read_sync_log_entries(db_path, limit=20)
    assert len(all_entries) == 4  # divisor '====' descartado
    assert all_entries[0]["event"] == "lock_busy"
    assert all_entries[1]["error_type"] == "ZeppCloudFetchError"
    assert "abcdef1234567890" not in all_entries[1]["message"]
    assert "192.168.1.50" not in all_entries[1]["message"]
    assert "segredo123" not in all_entries[1]["message"]
    assert "privado" not in all_entries[1]["message"]
    assert "[caminho]" in all_entries[1]["message"]
    assert "[ip]" in all_entries[1]["message"]
    assert "E:\\secreto" not in all_entries[3]["message"]

    only_errors = read_sync_log_entries(db_path, level="ERROR")
    assert len(only_errors) == 1
    assert only_errors[0]["source"] == "zepp"

    lock_search = read_sync_log_entries(db_path, source="lock", query="reconciliação")
    assert len(lock_search) == 1
    assert lock_search[0]["status"] == "lock_busy"


def test_file_sync_lock_tracks_and_clears_owner_metadata(tmp_path: Path):
    lock_file = tmp_path / "sync.lock"
    assert read_sync_lock_owner(lock_file) is None

    with file_sync_lock(lock_file, timeout_seconds=1.0, owner="startup_reconcile"):
        holder = read_sync_lock_owner(lock_file)
        assert holder is not None
        assert holder["owner"] == "startup_reconcile"
        assert holder["label"] == "reconciliação/backup de inicialização"

        with pytest.raises(SyncLockTimeoutError, match="reconciliação/backup de inicialização"):
            with file_sync_lock(lock_file, timeout_seconds=0.1, poll_interval=0.05):
                pass

    assert read_sync_lock_owner(lock_file) is None


def test_pipeline_runs_surfaces_interrupted_and_lock_busy_events(client: TestClient):
    repo = LongevityRepository(get_db_path())
    # Execução completa normal: não deve gerar duplicata a partir de SyncState
    repo.log_pipeline_run("SyncState:run", 0, "running", "http")
    repo.log_pipeline_run("SyncState:zepp", 0, "running", "http")
    repo.log_pipeline_run("Zepp", 2, "SUCESSO", "Importados 2 registros")
    repo.log_pipeline_run("SyncState:zepp", 2, "success", "http")
    repo.log_pipeline_run("SyncState:run", 0, "success", "http")

    # Execução interrompida na etapa Zepp + tentativa bloqueada por lock
    repo.log_pipeline_run("SyncState:run", 0, "running", "http")
    repo.log_pipeline_run("SyncState:zepp", 0, "running", "http")
    repo.log_pipeline_run("SyncState:lock", 0, "lock_busy", "http")

    resp = client.get("/api/pipeline-runs?limit=10")
    assert resp.status_code == 200
    rows = resp.json()

    statuses = [row["status"] for row in rows]
    assert "interrupted" in statuses
    assert "lock_busy" in statuses
    assert "SUCESSO" in statuses
    assert len(rows) == 3  # 1 Zepp legado + 1 interrupted + 1 lock_busy

    interrupted = next(row for row in rows if row["status"] == "interrupted")
    assert "etapa Zepp" in interrupted["log_summary"]
    lock_row = next(row for row in rows if row["status"] == "lock_busy")
    assert lock_row["source"] == "SyncLock"

    status_resp = client.get("/api/sync/status?details=true")
    assert status_resp.status_code == 200
    assert status_resp.json()["last_status"] == "interrupted"
    assert "Zepp" in (status_resp.json()["last_error"] or "")


def test_http_sync_writes_searchable_logs_and_exposes_logs_endpoint(client: TestClient, monkeypatch):
    metrics = importlib.import_module("backend.app.routers.metrics")
    monkeypatch.setattr(
        metrics,
        "import_zepp_data",
        lambda *_a, **_k: {"status": "SUCESSO", "records_inserted": 1},
    )
    monkeypatch.setattr(
        metrics,
        "import_google_health_data",
        lambda *_a, **_k: {"status": "SUCESSO", "records_inserted": 0},
    )
    hevy = importlib.import_module("longevidade.ingestion.hevy_client")
    monkeypatch.setattr(hevy.HevyCredentials, "get_api_key", lambda: None)

    sync_resp = client.post("/api/sync/all")
    assert sync_resp.status_code == 200

    # Simula lock ocupado durante reconciliação de startup
    lock_file = get_db_path().parent / "sync.lock"
    with file_sync_lock(lock_file, timeout_seconds=1.0, owner="startup_reconcile"):
        conflict = client.post("/api/sync/all")
        assert conflict.status_code == 409
        assert "reconciliação/backup de inicialização" in conflict.json()["detail"]

    logs_resp = client.get("/api/pipeline-runs/logs?limit=50")
    assert logs_resp.status_code == 200
    assert logs_resp.headers.get("cache-control") == "no-store"
    payload = logs_resp.json()
    assert payload["total_returned"] >= 3
    events = [entry.get("event") for entry in payload["entries"]]
    assert "sync_done" in events
    assert "lock_busy" in events

    filtered = client.get("/api/pipeline-runs/logs?level=WARNING&source=lock&q=inicialização").json()
    assert filtered["total_returned"] == 1
    assert filtered["entries"][0]["status"] == "lock_busy"


def test_needs_timeline_reconcile_skips_when_already_synced(tmp_path: Path):
    db = tmp_path / "synthetic.sqlite3"
    initialize_db(db)
    assert needs_timeline_reconcile(db) is True

    service = get_timeline_service(db)
    reconcile_with_backup(service, db, lock_owner="startup_reconcile")
    assert needs_timeline_reconcile(db) is False

    # Novo treino inserido deve exigir nova reconciliação
    repo = LongevityRepository(db)
    repo.upsert_workouts([
        {
            "id": "w-new-1",
            "workout_date": "2026-12-15",
            "workout_time": "08:00",
            "category": "Corrida",
            "activity_type": "Corrida",
            "duration_min": 30.0,
            "calories": 300,
            "distance_km": 5.0,
            "source": "Zepp",
        }
    ])
    assert needs_timeline_reconcile(db) is True


def test_workout_details_skips_redundant_disk_write_when_unchanged(tmp_path: Path, monkeypatch):
    scripts_dir = Path(__file__).resolve().parent.parent / "integrations" / "zepp" / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import fetch_zepp_data

    monkeypatch.setattr(fetch_zepp_data, "DATA_DIR", tmp_path)
    existing_payload = {
        "items": [
            {
                "timestamp": "1795000001",
                "trackid": "1795000001",
                "sport": "run",
                "sport_code": 1,
                "source": "run.huami.com",
                "status": "complete",
                "detail": {"data": {"trackid": "1795000001"}},
            }
        ],
        "collection_complete": True,
    }
    details_file = tmp_path / "workout_details.json"
    details_file.write_text(json.dumps(existing_payload), encoding="utf-8")

    saved_files: list[str] = []
    real_save_json = fetch_zepp_data.save_json

    def spy_save_json(data: dict, filename: str):
        saved_files.append(filename)
        return real_save_json(data, filename)

    def fake_cmd(subcommand: str, *_args: str):
        if subcommand == "run-history":
            return {"data": {"summary": [{"trackid": "1795000001", "type": 1, "source": "run.huami.com"}]}}
        if subcommand == "band-data":
            return {"data": []}
        return {"items": []}

    with (
        patch.object(fetch_zepp_data, "run_zepp_cmd", side_effect=fake_cmd),
        patch.object(fetch_zepp_data, "save_json", side_effect=spy_save_json),
        patch.object(fetch_zepp_data, "archive_snapshot_payloads", return_value=0),
    ):
        result = fetch_zepp_data.fetch_all_data(days=2, mode="custom", enabled_streams={"workout_details"})

    assert "workout_details.json" not in saved_files
    assert result["workout_details"]["collection_complete"] is True
    assert len(result["workout_details"]["items"]) == 1


def test_atomic_write_json_retries_transient_permission_error(tmp_path: Path, monkeypatch):
    scripts_dir = Path(__file__).resolve().parent.parent / "integrations" / "zepp" / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    import storage_utils

    target = tmp_path / "sample.json"
    calls = {"count": 0}
    real_replace = os.replace

    def flaky_replace(src, dst):
        calls["count"] += 1
        if calls["count"] < 3:
            raise PermissionError("locked temporarily")
        return real_replace(src, dst)

    monkeypatch.setattr(storage_utils.os, "replace", flaky_replace)
    monkeypatch.setattr(storage_utils.time, "sleep", lambda _s: None)

    storage_utils.atomic_write_json(target, {"ok": True})
    assert calls["count"] == 3
    assert json.loads(target.read_text(encoding="utf-8")) == {"ok": True}
    assert not (tmp_path / ".sample.json.tmp").exists()
