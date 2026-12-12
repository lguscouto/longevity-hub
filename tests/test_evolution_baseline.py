from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
from types import SimpleNamespace
import zipfile

from fastapi.testclient import TestClient
import pytest

from longevidade.backup import create_backup, verify_backup
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import GoogleHealthClient, GoogleHealthCredentials
from longevidade.ingestion.google_importer import sync_google_health_api
from scripts import run_scheduled_sync


@pytest.fixture
def evolution_repository(tmp_path: Path) -> LongevityRepository:
    db_path = tmp_path / "evolution-baseline.sqlite3"
    initialize_db(db_path)
    return LongevityRepository(db_path)


def test_daily_metrics_distinguish_empty_day_zero_and_pressure_only(client: TestClient) -> None:
    for payload in (
        {"date_ref": "2026-01-02", "steps": 0},
        {"date_ref": "2026-01-03", "systolic_bp": 118, "diastolic_bp": 76},
    ):
        result = client.post("/api/metrics", json=payload)
        assert result.status_code == 200

    result = client.get("/api/metrics", params={"start_date": "2026-01-01", "end_date": "2026-01-03"})
    assert result.status_code == 200
    zero, pressure = result.json()
    assert zero["date_ref"] == "2026-01-02"
    assert zero["steps"] == 0
    assert zero["metric_provenance"]["steps"]["source"] == "Manual"
    assert pressure["date_ref"] == "2026-01-03"
    assert pressure["steps"] is None
    assert (pressure["systolic_bp"], pressure["diastolic_bp"]) == (118, 76)
    assert set(pressure["metric_provenance"]) == {"systolic_bp", "diastolic_bp"}


def test_google_daily_provenance_distinguishes_devices(
    evolution_repository: LongevityRepository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    watch, scale = "Relógio sintético", "Balança sintética"
    points = {
        "steps": {
            "startTime": f"{day}T08:00:00Z",
            "steps": {"count": 4200},
            "dataSource": {"device": {"displayName": watch}},
        },
        "weight": {
            "startTime": f"{day}T08:10:00Z",
            "weight": {"kilograms": 75.1},
            "dataSource": {"device": {"displayName": scale}},
        },
    }
    google_client = GoogleHealthClient(
        credentials=GoogleHealthCredentials(access_token="synthetic-token"),
        token_path=tmp_path / "synthetic-token.json",
    )
    monkeypatch.setattr(google_client, "daily_roll_up", lambda *_args, **_kwargs: ([], None))
    monkeypatch.setattr(google_client, "fetch_data_points", lambda data_type, **_kwargs: ([points[data_type]], None))

    outcome = sync_google_health_api(
        evolution_repository, days=2, client=google_client, selected_types=["steps", "weight"],
    )

    assert outcome["status"] == "SUCESSO"
    daily = evolution_repository.get_daily_metric_by_date(day)
    assert daily is not None
    assert (daily["steps"], daily["weight_kg"]) == (4200, 75.1)
    with evolution_repository._get_connection() as connection:
        raw_sources = dict(connection.execute("SELECT data_type, source FROM health_data_points WHERE provider = 'google_health'"))
    assert raw_sources == {"steps": watch, "weight": scale}
    quality = evolution_repository.get_daily_metric_quality_map([day])[day]
    assert quality["steps"]["device_id"] == watch
    assert quality["weight_kg"]["device_id"] == scale
    assert quality["weight_kg"]["coverage_pct"] is None
    assert quality["weight_kg"]["quality_status"] == "not_verifiable"
    assert quality["weight_kg"]["measured_at"].startswith(day + "T08:10")
    assert quality["weight_kg"]["ingested_at"] > quality["weight_kg"]["measured_at"]


def test_scheduled_sync_reports_a_structured_hevy_failure(
    evolution_repository: LongevityRepository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        run_scheduled_sync, "import_zepp_data", lambda *_args, **_kwargs: {"status": "SUCESSO", "records_inserted": 1},
    )
    monkeypatch.setattr(
        run_scheduled_sync, "import_google_health_data",
        lambda *_args, **_kwargs: {"status": "SUCESSO", "records_inserted": 1},
    )
    monkeypatch.setattr(run_scheduled_sync, "GoogleHealthClient", lambda: SimpleNamespace(is_authenticated=lambda: False))
    monkeypatch.setattr(run_scheduled_sync.HevyCredentials, "get_api_key", lambda: "synthetic-token")
    monkeypatch.setattr(run_scheduled_sync, "HevyClient", object)
    monkeypatch.setattr(
        run_scheduled_sync, "sync_hevy_workouts", lambda **_kwargs: {"status": "ERRO", "records_inserted": 0},
    )

    result = run_scheduled_sync.run_sync(
        repo=evolution_repository,
        db_path=tmp_path / "evolution-baseline.sqlite3",
        skip_kdm=True,
        logger=logging.getLogger(__name__),
    )

    assert result["zepp"]["status"] == result["google_health"]["local"]["status"] == "SUCESSO"
    assert result["hevy"]["status"] == "ERRO"
    run = next(run for run in evolution_repository.get_pipeline_runs() if run["source"] == "ScheduledSync")
    assert run["status"] == "AVISO"
    assert result["status"] == "partial"
    assert result["success"] is False
    assert result["errors"]


def test_interrupted_backup_does_not_publish_an_archive_and_allows_retry(
    evolution_repository: LongevityRepository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    evolution_repository.upsert_daily_metric({"date_ref": "2026-01-02", "steps": 0})
    database = tmp_path / "evolution-baseline.sqlite3"
    photos = tmp_path / "synthetic-photos"
    photos.mkdir()
    photo = photos / "synthetic.jpg"
    photo.write_bytes(b"synthetic")
    destination = tmp_path / "backup.zip"
    original_open = zipfile.ZipFile.open

    def interrupt_photo_write(archive, name, mode="r", **kwargs):
        if name == "photos/synthetic.jpg" and mode == "w":
            raise InterruptedError("interrupção sintética no empacotamento")
        return original_open(archive, name, mode, **kwargs)

    with monkeypatch.context() as interrupted:
        interrupted.setattr(zipfile.ZipFile, "open", interrupt_photo_write)
        with pytest.raises(InterruptedError, match="interrupção sintética"):
            create_backup(database, destination, photos_dir=photos)

    assert not destination.exists()
    row = evolution_repository.get_daily_metric_by_date("2026-01-02")
    assert row is not None and row["steps"] == 0

    create_backup(database, destination, photos_dir=photos)
    verified = verify_backup(destination)
    assert verified["status"] == "valid"
    assert verified["manifest"]["photos_count"] == 1
