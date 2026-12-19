from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import GoogleHealthClient, GoogleHealthCredentials
from longevidade.ingestion.google_importer import sync_google_health_api


def _batch(day, source, **metrics):
    quality = [
        {"date_ref": day, "metric_key": key, "source": source, "quality_status": "not_verifiable",
         "method": "manual_entry" if source == "Manual" else f"{source}_daily",
         "observed_at": "2026-12-10T19:00:00Z", "measured_at": f"{day}T07:00:00Z"}
        for key in metrics
    ]
    return {"date_ref": day, "source": source, **metrics}, quality


def test_import_order_retry_and_legacy_protection(tmp_path: Path):
    day = "2026-12-10"
    sources = [
        [_batch(day, "Zepp", steps=5000, weight_kg=81, rhr_bpm=57, hrv_ms=39)],
        [_batch(day, "GoogleHealthAPI", steps=4700, weight_kg=80, rhr_bpm=60, hrv_ms=40)],
    ]
    outputs = []
    for index, batches in enumerate((sources, sources[::-1])):
        db = tmp_path / f"order-{index}.sqlite3"
        initialize_db(db)
        repo = LongevityRepository(db)
        manual, quality = _batch(day, "Manual", rhr_bpm=52)
        repo.upsert_daily_metric(manual, quality_items=quality)
        repo.upsert_daily_metric({"date_ref": day, "hrv_ms": 42})
        for batch in batches:
            repo.project_daily_import(batch)
        snapshot = repo.get_daily_metrics_with_quality(days=1)
        for batch in reversed(batches):
            assert repo.project_daily_import(batch) == (0, 0)
        assert repo.get_daily_metrics_with_quality(days=1) == snapshot
        with repo._get_connection() as conn:
            archived = [tuple(row) for row in conn.execute(
                "SELECT data_type, source, value FROM health_data_points WHERE provider='daily_projection' ORDER BY id"
            )]
        assert len(archived) == 6  # Duas fontes para cada métrica nova e para a edição manual protegida.
        rows, by_day = snapshot
        outputs.append((([{key: val for key, val in row.items() if key not in {"created_at", "updated_at"}} for row in rows], by_day), archived))
    assert outputs[0] == outputs[1]
    (rows, by_day), _ = outputs[0]
    assert (rows[0]["steps"], rows[0]["weight_kg"], rows[0]["rhr_bpm"], rows[0]["hrv_ms"]) == (5000, 80, 52, 42)
    assert by_day[day]["steps"]["source"] == "Zepp"
    assert by_day[day]["weight_kg"]["source"] == "GoogleHealthAPI"
    assert by_day[day]["rhr_bpm"]["source"] == "Manual"
    assert "hrv_ms" not in by_day[day]


def test_google_civil_date_and_old_raw_replay(tmp_path: Path, monkeypatch):
    instant = datetime.now(timezone.utc) - timedelta(days=1)
    day = instant.date().isoformat()
    civil = (instant - timedelta(days=1)).date().isoformat()
    db = tmp_path / "google.sqlite3"
    initialize_db(db)
    repo = LongevityRepository(db)
    old = {"id": "same-weight", "provider": "google_health", "data_type": "weight", "value": 79, "raw_json": "{}"}
    repo.insert_health_data_points([old])
    sample = {
        "id": "same-weight",
        "weight": {"kilograms": 80, "sampleTime": {"physicalTime": day + "T01:00:00Z", "civilTime": civil + "T22:00:00"}},
        "dataSource": {"device": {"displayName": "Balança de teste"}},
    }
    client = GoogleHealthClient(
        credentials=GoogleHealthCredentials(access_token="synthetic"),
        token_path=tmp_path / "google.json",
    )
    monkeypatch.setattr(client, "fetch_data_points", lambda *_args, **_kwargs: ([sample, sample], None))
    result = sync_google_health_api(repo, days=4, client=client, selected_types=["weight"])
    assert result["records_inserted"] == result["raw_inserted"] == 1
    assert repo.get_daily_metric_by_date(civil)["weight_kg"] == 80
    replay = sync_google_health_api(repo, days=4, client=client, selected_types=["weight"])
    assert replay["records_inserted"] == replay["raw_inserted"] == 0
    sample["id"] = "new-weight"
    assert sync_google_health_api(repo, days=4, client=client, selected_types=["weight"])["raw_inserted"] == 1
    assert repo.get_daily_metric_by_date(day) is None
    assert repo.get_daily_metric_by_date(civil)["weight_kg"] == 80
    detail = repo.get_daily_metric_quality_map([civil])[civil]["weight_kg"]
    assert detail["device_id"] == "Balança de teste"
    assert detail["measured_at"].startswith(day + "T01:00")
    assert detail["coverage_pct"] is None
    assert detail["sample_count"] == 1
    manual, quality = _batch(civil, "Manual", weight_kg=78)
    repo.upsert_daily_metric(manual, quality_items=quality)
    assert repo.get_latest_weight_measurement()["weight_kg"] == 78
    with repo._get_connection() as conn:
        assert conn.execute("SELECT value, raw_json FROM health_data_points WHERE id='same-weight'").fetchone()[:] == (79, "{}")


def test_metrics_api_exposes_prospective_timestamps(client: TestClient):
    from backend.app.config import get_db_path

    day = "2026-12-10"
    repo = LongevityRepository(get_db_path())
    repo.project_daily_import([_batch(day, "Zepp", steps=0)])
    row, = client.get("/api/metrics", params={"start_date": day, "end_date": day}).json()
    assert row["steps"] == 0
    detail = row["metric_provenance"]["steps"]
    assert detail["measured_at"].startswith(day + "T07:00")
    assert detail["ingested_at"] == "2026-12-10T19:00:00Z"
    assert detail["coverage_pct"] is None
    assert "original_reference" not in detail


def test_google_steps_fallback_deduplicates_and_selects_same_stream_in_reverse(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    points = [
        {"id": key, "startTime": f"{day}T08:{minute:02d}:00Z", "steps": {"count": count},
         "dataSource": {"device": {"displayName": device}}}
        for key, minute, count, device in (
            ("watch-1", 0, 500, "Relógio"), ("watch-2", 10, 600, "Relógio"), ("phone-1", 0, 800, "Telefone"),
        )
    ]
    client = GoogleHealthClient(
        credentials=GoogleHealthCredentials(access_token="synthetic"),
        token_path=tmp_path / "google.json",
    )
    for received in (points + points[:1], list(reversed(points + points[:1]))):
        monkeypatch.setattr(client, "fetch_data_points", lambda *_args, samples=received, **_kwargs: (samples, None))
        result, errors = client.fetch_daily_metrics_summary(days=2, selected_types=["steps"])
        assert errors == []
        assert result[0]["steps"] == 1100
        assert len(client.last_collected_raw_points) == 3
        provenance = client.last_collected_metric_provenance[(day, "steps")]
        assert provenance["device_id"] == "Relógio"
        assert provenance["raw_ids"] == ["watch-1", "watch-2"]


def test_civil_only_google_sample_does_not_invent_utc_time(tmp_path, monkeypatch):
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    sample = {
        "weight": {"kilograms": 80, "sampleTime": {"civilTime": {
            "date": {"year": day.year, "month": day.month, "day": day.day},
            "time": {"hours": 7},
        }}},
        "recordedAt": day.isoformat() + "T16:00:00Z",
    }
    client = GoogleHealthClient(
        credentials=GoogleHealthCredentials(access_token="synthetic"),
        token_path=tmp_path / "google.json",
    )
    monkeypatch.setattr(client, "fetch_data_points", lambda *_args, **_kwargs: ([sample], None))
    client.fetch_daily_metrics_summary(days=2, selected_types=["weight"])
    assert client.last_collected_metric_provenance[(day.isoformat(), "weight_kg")]["measured_at"] is None
    assert client.last_collected_raw_points[0]["start_time"] == day.isoformat() + "T07:00:00"
