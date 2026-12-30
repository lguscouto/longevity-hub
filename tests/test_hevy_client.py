from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

from longevidade.context.backfill import reconcile_all_sources
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.hevy_client import (
    HevyClient,
    HevyCredentials,
    normalize_hevy_workout,
    sync_hevy_workouts,
)


def test_hevy_credentials_save_and_get(tmp_path: Path, monkeypatch):
    token_file = tmp_path / "hevy_token.json"
    monkeypatch.delenv("HEVY_API_KEY", raising=False)

    HevyCredentials.save_api_key("test-key-123456", token_path=token_file)
    retrieved = HevyCredentials.get_api_key(token_path=token_file)
    assert retrieved == "test-key-123456"

    HevyCredentials.delete_api_key(token_path=token_file)
    assert not token_file.exists()
    assert HevyCredentials.get_api_key(token_path=token_file) is None


def test_normalize_hevy_workout():
    raw = {
        "id": "hw_123",
        "title": "Treino Costas & Bíceps",
        "start_time": "2026-09-15T14:00:00Z",
        "end_time": "2026-09-15T15:00:00Z",
        "exercises": [
            {
                "title": "Puxada Frontal",
                "exercise_template_id": "PULL_01",
                "notes": "Execução controlada",
                "sets": [
                    {"set_type": "warmup", "weight_kg": 40.0, "reps": 12},
                    {"set_type": "normal", "weight_kg": 60.0, "reps": 10},
                    {"set_type": "normal", "weight_kg": 65.0, "reps": 8},
                ],
            },
            {
                "title": "Rosca Direta",
                "exercise_template_id": "CURL_01",
                "notes": "",
                "sets": [
                    {"set_type": "normal", "weight_kg": 15.0, "reps": 10},
                    {"set_type": "drop_set", "weight_kg": 10.0, "reps": 12},
                ],
            },
        ],
    }

    norm = normalize_hevy_workout(raw)
    assert norm["id"] == "hw_123"
    assert norm["workout_date"] == "2026-09-15"
    assert norm["workout_time"] == "11:00"
    assert norm["duration_min"] == 60.0
    assert norm["source"] == "Hevy"
    assert norm["category"] == "Treino Força"
    assert norm["title"] == "Treino Costas & Bíceps"

    # Volume: (40*12) + (60*10) + (65*8) + (15*10) + (10*12) = 480 + 600 + 520 + 150 + 120 = 1870
    assert norm["volume_kg"] == 1870.0
    assert norm["sets_count"] == 5
    assert norm["reps_count"] == 52

    assert len(norm["exercises"]) == 2
    assert norm["exercises"][0]["title"] == "Puxada Frontal"
    assert len(norm["exercises"][0]["sets"]) == 3
    assert norm["exercises"][0]["sets"][1]["weight_kg"] == 60.0


def test_normalize_hevy_workout_converts_utc_across_midnight():
    raw = {
        "id": "hw_midnight",
        "title": "Treino Noturno Sintético",
        "start_time": "2026-05-10T00:45:00+00:00",
        "end_time": "2026-05-10T01:45:00+00:00",
        "exercises": [],
    }

    norm_sp = normalize_hevy_workout(raw)
    assert norm_sp["workout_date"] == "2026-05-09"
    assert norm_sp["workout_time"] == "21:45"
    assert norm_sp["duration_min"] == 60.0

    norm_manaus = normalize_hevy_workout(raw, tz="America/Manaus")
    assert norm_manaus["workout_date"] == "2026-05-09"
    assert norm_manaus["workout_time"] == "20:45"

    norm_fallback = normalize_hevy_workout(raw, tz="Invalid/Timezone")
    assert norm_fallback["workout_date"] == "2026-05-09"
    assert norm_fallback["workout_time"] == "21:45"


def test_sync_hevy_respects_profile_timezone_and_health_events_roundtrip(tmp_path: Path):
    db_file = tmp_path / "test_hevy_tz.sqlite3"
    initialize_db(db_file)
    repo = LongevityRepository(db_file)
    repo.upsert_user_profile({"timezone": "America/Sao_Paulo"})

    mock_client = MagicMock(spec=HevyClient)
    mock_client.is_configured.return_value = True
    mock_client.fetch_all_workouts.return_value = (
        [
            {
                "id": "hw_tz_01",
                "title": "Treino Força Sintético",
                "start_time": "2026-05-10T00:45:35+00:00",
                "end_time": "2026-05-10T01:35:35+00:00",
                "exercises": [],
            }
        ],
        None,
    )

    res = sync_hevy_workouts(repo=repo, client=mock_client)
    assert res["status"] == "SUCESSO"

    details = repo.get_workout_details("hw_tz_01")
    assert details is not None
    assert details["workout_date"] == "2026-05-09"
    assert details["workout_time"] == "21:45"
    assert details["duration_min"] == 50.0

    reconcile_all_sources(db_file)
    with repo._get_connection() as conn:
        event = conn.execute(
            "SELECT date_ref, time_ref, timestamp FROM health_events WHERE source_key = ?",
            ("workout:hw_tz_01",),
        ).fetchone()
    assert event is not None
    assert event["date_ref"] == "2026-05-09"
    assert event["time_ref"] == "21:45"
    assert event["timestamp"] == "2026-05-10T00:45:00Z"


def test_sync_retries_old_titles_and_rolls_back_failed_links(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_longevity.sqlite3"
    initialize_db(db_file)
    repo = LongevityRepository(db_file)
    workout = {
        "id": "old", "source": "Hevy", "workout_date": "2026-01-01", "title": "Original",
        "exercises": [{"title": "Rosca Invertida (Barra)", "sets": [{"reps": 10}]}],
    }
    repo.upsert_hevy_workouts([workout])
    with repo._get_connection() as conn, conn:
        conn.execute("DELETE FROM exercise_mappings WHERE exercise_title = ?", ("Rosca Invertida (Barra)",))
    client = MagicMock(spec=HevyClient)
    client.is_configured.return_value = True
    client.fetch_all_workouts.return_value = ([], None)
    assert sync_hevy_workouts(repo, client)["records_inserted"] == 0
    assert repo.get_exercise_mappings()["Rosca Invertida (Barra)"]["catalog_exercise_id"] == "0080"

    def fail_matching(*args):
        raise RuntimeError("Falha de teste")

    monkeypatch.setattr(repo, "_ensure_titles_mapped", fail_matching)
    changed = {**workout, "title": "Atualizado", "exercises": [{"title": "Rosca Direta (Barra W)"}]}
    with pytest.raises(RuntimeError, match="Falha de teste"):
        repo.upsert_hevy_workouts([changed])
    session, = repo.athlete_sessions("2026-01-01", "2026-01-01")
    assert session["title"] == "Original"
    assert session["exercises"][0]["sets"][0]["reps"] == 10


def test_sync_hevy_workouts(tmp_path: Path):
    db_file = tmp_path / "test_longevity.sqlite3"
    initialize_db(db_file)
    repo = LongevityRepository(db_file)

    mock_client = MagicMock(spec=HevyClient)
    mock_client.is_configured.return_value = True

    now = datetime.now(timezone.utc)
    start_time = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end_time = (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    sample_workout = {
        "id": "hevy_test_01",
        "title": "Treino Pernas",
        "start_time": start_time,
        "end_time": end_time,
        "exercises": [
            {
                "title": "Agachamento Livre",
                "sets": [
                    {"set_type": "normal", "weight_kg": 100.0, "reps": 8},
                ],
            }
        ],
    }

    mock_client.fetch_all_workouts.return_value = ([sample_workout], None)

    res = sync_hevy_workouts(repo=repo, client=mock_client)
    assert res["status"] == "SUCESSO"
    assert res["records_inserted"] == 1
    assert res["records_read"] == 1

    # A consulta do mapa precisa funcionar antes de abrir o detalhe do treino.
    snapshot = repo.athlete_sessions("2000-01-01", "2100-01-01")
    assert snapshot[0]["exercises"][0]["target"] == "glutes"
    assert repo.get_exercise_mappings()["Agachamento Livre"]["is_manual"] == 0
    repo.set_exercise_mapping("Agachamento Livre", "0025")
    sync_hevy_workouts(repo=repo, client=mock_client)
    mapping = repo.get_exercise_mappings()["Agachamento Livre"]
    assert mapping["is_manual"] == 1
    assert mapping["catalog_exercise_id"] == "0025"

    # Verifica persistência no banco
    expected_local = (now - timedelta(hours=2)).astimezone(ZoneInfo("America/Sao_Paulo"))
    details = repo.get_workout_details("hevy_test_01")
    assert details is not None
    assert details["workout_date"] == expected_local.strftime("%Y-%m-%d")
    assert details["workout_time"] == expected_local.strftime("%H:%M")
    assert details["title"] == "Treino Pernas"
    assert details["volume_kg"] == 800.0
    assert len(details["exercises"]) == 1
    assert details["exercises"][0]["title"] == "Agachamento Livre"
    assert len(details["exercises"][0]["sets"]) == 1
    assert details["exercises"][0]["sets"][0]["weight_kg"] == 100.0

    # Verifica KPIs
    summary = repo.get_workouts_summary(days=30)
    assert summary["total_workouts"] == 1
    assert summary["hevy_workouts"] == 1
    assert summary["total_volume_kg"] == 800.0
