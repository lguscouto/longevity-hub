import pytest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.google_health_client import (
    GoogleHealthClient,
    GoogleHealthCredentials,
)
from longevidade.ingestion.google_importer import sync_google_health_api


@pytest.fixture
def repo(tmp_path: Path) -> LongevityRepository:
    db_file = tmp_path / "test_longevity.sqlite3"
    initialize_db(db_file)
    return LongevityRepository(db_file)


def test_sync_google_health_api_idempotency(repo: LongevityRepository, tmp_path: Path):
    """Executar o sync duas vezes com os mesmos dados deve manter exatamente 1 registro por data."""
    creds = GoogleHealthCredentials(access_token="valid_token")
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    mock_records = [
        {
            "date_ref": "2026-08-18",
            "source": "GoogleHealthAPI",
            "steps": 9500,
            "rhr_bpm": 58.0,
            "sleep_minutes": 460,
            "sleep_deep_min": 95,
        }
    ]

    with patch.object(client, "fetch_daily_metrics_summary", return_value=(mock_records, [])):
        # Primeiro sync
        res1 = sync_google_health_api(repo, days=1, client=client)
        assert res1["status"] == "SUCESSO"
        assert res1["records_inserted"] == 1

        # Segundo sync (idempotente)
        res2 = sync_google_health_api(repo, days=1, client=client)
        assert res2["status"] == "SUCESSO"
        assert res2["records_inserted"] == 0

        # Verifica banco de dados
        daily = repo.get_daily_metrics(days=5)
        assert len(daily) == 1
        assert daily[0]["date_ref"] == "2026-08-18"
        assert daily[0]["steps"] == 9500
        assert daily[0]["rhr_bpm"] == 58.0


def test_sync_google_health_reauthentication_required(repo: LongevityRepository, tmp_path: Path):
    """Se o refresh token falhar com invalid_grant, reporta reautenticação necessária."""
    creds = GoogleHealthCredentials(
        access_token=None,
        refresh_token="expired_refresh_token",
        reauthentication_required=True,
        last_error="Refresh token expirado",
    )
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    res = sync_google_health_api(repo, days=7, client=client)
    assert res["status"] == "AVISO"
    assert res["records_inserted"] == 0
    assert "Reautenticação necessária" in res["summary"]


def test_sync_google_health_persists_raw_layer(repo: LongevityRepository, tmp_path: Path):
    """P1.3: Verifica que a sincronização persiste os pontos brutos em health_data_points preservando raw_json."""
    creds = GoogleHealthCredentials(access_token="valid_token")
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    mock_raw_points = [
        {
            "id": "raw_step_01",
            "provider": "google_health",
            "data_type": "steps",
            "source": "Pixel Watch",
            "start_time": "2026-08-18T10:00:00Z",
            "end_time": "2026-08-18T11:00:00Z",
            "recorded_at": "2026-08-18T10:00:00Z",
            "value": 4500.0,
            "unit": "count",
            "raw_json": '{"steps": {"count": 4500}}',
        }
    ]
    mock_records = [{"date_ref": "2026-08-18", "steps": 4500}]

    def mock_fetch(*args, **kwargs):
        client.last_collected_raw_points = mock_raw_points
        return mock_records, []

    with patch.object(client, "fetch_daily_metrics_summary", side_effect=mock_fetch):
        res = sync_google_health_api(repo, days=1, client=client)
        assert res["status"] == "SUCESSO"
        assert "pontos brutos arquivados" in res["summary"]

        # Verifica na tabela health_data_points
        with repo._get_connection() as conn:
            row = conn.execute("SELECT provider, data_type, value, raw_json FROM health_data_points WHERE id = 'raw_step_01';").fetchone()
            assert row is not None
            assert row[0] == "google_health"
            assert row[1] == "steps"
            assert row[2] == 4500.0
            assert '{"steps": {"count": 4500}}' in row[3]


def test_provider_errors_are_not_persisted_or_returned(repo: LongevityRepository, tmp_path: Path):
    creds = GoogleHealthCredentials(access_token="valid_token")
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")
    with patch.object(client, "fetch_daily_metrics_summary", return_value=([], ["segredo-simulado-do-provedor"])):
        result = sync_google_health_api(repo, client=client)
    assert result["status"] == "ERRO"
    assert "segredo-simulado-do-provedor" not in str(result)
    with repo._get_connection() as conn:
        dump = "\n".join(conn.iterdump())
    assert "segredo-simulado-do-provedor" not in dump


def test_sync_google_health_api_persists_extended_metrics_and_provenance(repo: LongevityRepository, tmp_path: Path):
    """Persistência completa de métricas estendidas v4 em daily_metrics e proveniência em daily_metric_quality."""
    creds = GoogleHealthCredentials(access_token="valid_token")
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")

    mock_records = [
        {
            "date_ref": "2026-09-10",
            "source": "GoogleHealthAPI",
            "source_device": "FITBIT",
            "steps": 10250,
            "calories": 2180,
            "rhr_bpm": 55.0,
            "sleep_minutes": 440,
            "sleep_start": "2026-09-09T23:10:00",
            "sleep_end": "2026-09-10T06:50:00",
            "respiratory_rate_rpm": 14.5,
            "skin_temp_delta_c": 0.14,
            "vo2_max": 48.2,
        }
    ]

    with patch.object(client, "fetch_daily_metrics_summary", return_value=(mock_records, [])) as mock_summary:
        res = sync_google_health_api(repo, days=7, client=client)
        assert res["status"] == "SUCESSO"
        assert res["records_inserted"] == 1
        mock_summary.assert_called_once_with(
            days=7,
            selected_types=None,
            prefer_rollup=True,
            include_extended_types=True,
        )

    row = repo.get_daily_metric_by_date("2026-09-10")
    assert row is not None
    assert row["steps"] == 10250
    assert row["calories"] == 2180
    assert row["respiratory_rate_rpm"] == 14.5
    assert row["skin_temp_delta_c"] == 0.14
    assert row["vo2_max"] == 48.2
    assert row["sleep_start"] == "2026-09-09T23:10:00"
    assert row["sleep_end"] == "2026-09-10T06:50:00"

    q_map = repo.get_daily_metric_quality_map(["2026-09-10"])["2026-09-10"]
    q_full = {item["metric_key"]: item for item in repo.get_daily_metric_quality("2026-09-10")}
    for key in ("steps", "calories", "respiratory_rate_rpm", "skin_temp_delta_c", "vo2_max"):
        assert key in q_map
        assert q_map[key]["source"] == "GoogleHealthAPI"
        assert q_map[key]["method"] == "google_health_v4"
        assert q_map[key]["device_id"] is None
        assert q_map[key]["coverage_pct"] is None
        assert q_full[key]["parser_version"] == "google-health-v4"
        assert q_full[key]["original_reference"].startswith("daily-observation:")
    for key in ("sleep_start", "sleep_end"):
        assert q_map[key]["source"] == "GoogleHealthAPI"
        assert q_full[key]["original_reference"] == q_full["sleep_minutes"]["original_reference"]


def test_sync_google_health_metric_and_provenance_roll_back_together(
    repo: LongevityRepository, tmp_path: Path, monkeypatch,
):
    creds = GoogleHealthCredentials(access_token="valid_token")
    client = GoogleHealthClient(credentials=creds, token_path=tmp_path / "token.json")
    monkeypatch.setattr(
        LongevityRepository,
        "_save_daily_metric_quality",
        staticmethod(lambda _conn, _items: (_ for _ in ()).throw(RuntimeError("quality write failed"))),
    )
    with patch.object(client, "fetch_daily_metrics_summary", return_value=([{
        "date_ref": "2026-09-11", "source": "GoogleHealthAPI", "steps": 9200,
    }], [])):
        with pytest.raises(RuntimeError, match="quality write failed"):
            sync_google_health_api(repo, days=1, client=client)

    assert repo.get_daily_metric_by_date("2026-09-11") is None
