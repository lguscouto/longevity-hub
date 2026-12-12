"""
Testes determinísticos para o importador Zepp (zepp_importer).

Usa fixtures sintéticas — nunca dados reais, diretórios reais ou APIs externas.
O módulo health_metrics.build_zepp_daily_record é simulado via módulo sintético
escrito em um diretório temporário, replicando o contrato que o importador espera.
"""

from __future__ import annotations

import json
import base64
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict
from zoneinfo import ZoneInfo
from unittest import mock

import pytest

from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository
import longevidade.ingestion.zepp_importer as zepp_importer
from longevidade.ingestion.zepp_importer import import_zepp_data


# ---------------------------------------------------------------------------
# Helpers para construir registros sintéticos
# ---------------------------------------------------------------------------

def _make_zepp_record(
    data_referencia: str,
    passos: int | None = 8500,
    sono_min: int | None = 420,
    sono_profundo: int | None = 90,
    sono_leve: int | None = 200,
    sono_rem: int | None = 100,
    tempo_acordado: int | None = 30,
    fc_repouso: float | None = 55.0,
    fc_media: float | None = 68.0,
    hrv: float | None = 62.0,
    readiness: float | None = 85.0,
    peso: float | None = None,
    imc: float | None = None,
    vo2: float | None = None,
    temperatura: float | None = None,
    estresse: int | None = None,
) -> Dict[str, Any]:
    record: Dict[str, Any] = {"data_referencia": data_referencia}
    if passos is not None:
        record["passos_zepp"] = passos
    if sono_min is not None:
        record["sono_zepp_min"] = sono_min
    if sono_profundo is not None:
        record["sono_profundo_min"] = sono_profundo
    if sono_leve is not None:
        record["sono_leve_min"] = sono_leve
    if sono_rem is not None:
        record["sono_rem_min"] = sono_rem
    if tempo_acordado is not None:
        record["tempo_acordado_min"] = tempo_acordado
    if fc_repouso is not None:
        record["fc_repouso_bpm"] = fc_repouso
    if fc_media is not None:
        record["fc_media_bpm"] = fc_media
    if hrv is not None:
        record["hrv_sono_ms"] = hrv
    if readiness is not None:
        record["readiness"] = readiness
    if peso is not None:
        record["peso_kg"] = peso
    if imc is not None:
        record["imc"] = imc
    if vo2 is not None:
        record["vo2_max"] = vo2
    if temperatura is not None:
        record["temperatura_c"] = temperatura
    if estresse is not None:
        record["amostras_estresse"] = estresse
    return record


def _escrever_mock_health_metrics(scripts_dir: Path) -> None:
    """
    Cria um módulo health_metrics.py sintético no diretório de scripts
    que simula a função build_zepp_daily_record. A função retorna registros
    pré-definidos através de um dicionário compartilhado (mock_records_by_date),
    permitindo que cada teste controle exatamente o que será retornado.
    """
    codigo = '''
from datetime import date
from pathlib import Path
from typing import Any, Dict, Optional

# Dicionário compartilhado: data ISO -> registro Zepp (ou None para simular falta de arquivo)
mock_records_by_date: Dict[str, Optional[Dict[str, Any]]] = {}
mock_calls: list[str] = []

def build_zepp_daily_record(data_dir: Path, ref_date: date) -> Optional[Dict[str, Any]]:
    date_str = ref_date.isoformat()
    mock_calls.append(date_str)
    return mock_records_by_date.get(date_str)

def reset_mock() -> None:
    mock_records_by_date.clear()
    mock_calls.clear()
'''
    scripts_dir.mkdir(parents=True, exist_ok=True)
    (scripts_dir / "health_metrics.py").write_text(codigo, encoding="utf-8")


@pytest.fixture
def repo(tmp_path) -> LongevityRepository:
    """Fixture que cria um banco SQLite temporário."""
    db_path = tmp_path / "longevity-test.sqlite3"
    initialize_db(db_path)
    return LongevityRepository(db_path)


@pytest.fixture
def zepp_env(tmp_path) -> Path:
    """
    Cria ambiente sintético para teste do Zepp:
      tmp_path/zepp_data/   -> data_dir (existe, mas vazio)
      tmp_path/scripts/     -> health_metrics.py mockado

    Retorna tmp_path (data_dir = tmp_path / "zepp_data").
    """
    scripts_dir = tmp_path / "scripts"
    _escrever_mock_health_metrics(scripts_dir)
    data_dir = tmp_path / "zepp_data"
    data_dir.mkdir(exist_ok=True)

    # Importa o módulo mock para termos acesso ao dicionário compartilhado
    sys.modules.pop("health_metrics", None)
    sys.path.insert(0, str(scripts_dir))
    # (A importação real será feita dinamicamente pelo import_zepp_data)

    return tmp_path  # caller constrói data_dir relativo


def _get_mock_module() -> Any:
    """Retorna o módulo health_metrics mockado, se já importado."""
    return sys.modules.get("health_metrics")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestZeppImporterSemDados:
    """Cenários onde não há dados sintéticos configurados."""

    def test_diretorio_inexistente(self, repo: LongevityRepository):
        """Quando o diretório não existe, retorna ERRO com summary descritivo."""
        inexistente = Path("/caminho/inexistente/zepp_data")
        resultado = import_zepp_data(inexistente, repo, days=5)

        assert resultado["status"] == "ERRO"
        assert resultado["records_inserted"] == 0
        assert resultado["records_read"] == 0
        assert "não existe" in resultado["summary"]

    def test_sem_health_metrics(self, repo: LongevityRepository, tmp_path):
        """Se scripts_dir não existir, import falha e retorna ERRO."""
        data_dir = tmp_path / "zepp_data"
        data_dir.mkdir(parents=True, exist_ok=True)
        # Não cria scripts_dir -> o import de health_metrics vai falhar

        from longevidade.ingestion.zepp_importer import import_zepp_data
        resultado = import_zepp_data(data_dir, repo, days=5)

        assert resultado["status"] == "ERRO"
        assert resultado["records_inserted"] == 0
        assert resultado["exception_type"] == "ImportError"

    def test_nenhum_registro_valido(self, repo: LongevityRepository, zepp_env: Path):
        """Se build_zepp_daily_record retorna None (arquivo ausente), todos os dias são rejeitados."""
        data_dir = zepp_env / "zepp_data"

        resultado = import_zepp_data(data_dir, repo, days=3)

        assert resultado["status"] == "SUCESSO"
        assert resultado["records_read"] == 3  # 3 dias tentados
        assert resultado["records_inserted"] == 0
        assert resultado["records_rejected"] == 3  # todos rejeitados
        assert "rejeitados" in resultado["summary"]


class TestZeppImporterComDados:
    """Cenários com registros sintéticos configurados."""

    def test_importa_registros_validos(self, repo: LongevityRepository, zepp_env: Path):
        """Importa N dias com dados completos e verifica contagem + persistência."""
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")

        hoje = date.today()
        for i in range(5):
            ref = hoje - timedelta(days=i)
            hm.mock_records_by_date[ref.isoformat()] = _make_zepp_record(
                data_referencia=ref.isoformat(),
                passos=10000 - i * 500,
                sono_min=420 + i * 10,
                fc_repouso=55.0 + i,
            )

        resultado = import_zepp_data(data_dir, repo, days=5)

        assert resultado["status"] == "SUCESSO"
        assert resultado["records_read"] == 5
        assert resultado["records_inserted"] == 5
        assert resultado["records_rejected"] == 0

        # Verifica persistência
        metrics = repo.get_daily_metrics(days=10)
        assert len(metrics) == 5
        steps_hoje = [m["steps"] for m in metrics if m["date_ref"] == hoje.isoformat()]
        assert len(steps_hoje) == 1
        assert steps_hoje[0] == 10000

    def test_quality_registra_metodo_dispositivo_parser_e_snapshot_hash(
        self, repo: LongevityRepository, zepp_env: Path
    ):
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"
        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")
        today = date.today()
        day = today.isoformat()
        hm.mock_records_by_date[day] = {
            **_make_zepp_record(data_referencia=day),
            "hrv_rmssd_media_ms": 56.0, "hrv_method": "RMSSD_mean", "hrv_source": "HRVRMSSD/real_data",
            "amostras_hrv_rmssd": 2,
            "rhr_method": "zepp_readiness_sleep_rhr", "rhr_stream": "readiness",
            "hrv_rmssd_series": [(f"{day}T06:00:00+00:00", 54.0, "watch-9"),
                                 (f"{day}T06:01:00+00:00", 58.0, "watch-9")],
        }
        (data_dir / "hrv.json").write_text('{"items":[]}', encoding="utf-8")
        (data_dir / "metadata.json").write_text(json.dumps({"manifest": "manifest.json"}), encoding="utf-8")
        (data_dir / "manifest.json").write_text(json.dumps({"files": [
            {"filename": "hrv.json", "sha256": "b" * 64},
            {"filename": "readiness.json", "sha256": "c" * 64},
        ]}), encoding="utf-8")

        result = import_zepp_data(data_dir, repo, collect=False, start_date=today, end_date=today)

        assert result["status"] == "SUCESSO"
        quality = next(item for item in repo.get_daily_metric_quality(day) if item["metric_key"] == "hrv_ms")
        assert quality["method"] == "RMSSD_mean"
        assert quality["device_id"] == "watch-9"
        assert quality["parser_version"] == "zepp-daily-v1"
        rhr_quality = next(item for item in repo.get_daily_metric_quality(day) if item["metric_key"] == "rhr_bpm")
        assert rhr_quality["method"] == "zepp_readiness_sleep_rhr"
        for item, sha in ((quality, "b"), (rhr_quality, "c")):
            with repo._get_connection() as conn:
                archived = conn.execute("SELECT raw_json FROM health_data_points WHERE id = ?", (item["original_reference"],)).fetchone()
            assert json.loads(archived[0])["source_reference"] == "sha256:" + sha * 64

    def test_aguarda_coleta_da_nuvem_antes_de_ler_snapshots(
        self, repo: LongevityRepository, zepp_env: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """O Sync Zepp precisa importar o snapshot atualizado pela coleta atual, não o anterior."""
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")
        hoje = date.today()
        fetch_calls: list[Path] = []

        def cloud_fetch_sincrono(received_scripts_dir: Path) -> None:
            fetch_calls.append(received_scripts_dir)
            hm.mock_records_by_date[hoje.isoformat()] = _make_zepp_record(
                data_referencia=hoje.isoformat(), passos=12345
            )

        monkeypatch.setattr(
            zepp_importer,
            "run_zepp_cloud_fetch",
            cloud_fetch_sincrono,
            raising=False,
        )

        resultado = import_zepp_data(data_dir, repo, days=1)

        assert fetch_calls == [scripts_dir]
        assert resultado["status"] == "SUCESSO"
        assert resultado["records_inserted"] == 1
        metrics = repo.get_daily_metrics(days=1)
        assert metrics[0]["date_ref"] == hoje.isoformat()
        assert metrics[0]["steps"] == 12345


    def test_mistura_validos_e_rejeitados(self, repo: LongevityRepository, zepp_env: Path):
        """Dias com registro None (sem arquivo) viram rejeitados; dias com dados viram inseridos."""
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")

        hoje = date.today()
        hm.mock_records_by_date[hoje.isoformat()] = _make_zepp_record(
            data_referencia=hoje.isoformat(), passos=8000
        )
        # ontem fica sem registro (None)
        hm.mock_records_by_date[(hoje - timedelta(days=1)).isoformat()] = None
        # anteontem com dados
        hm.mock_records_by_date[(hoje - timedelta(days=2)).isoformat()] = _make_zepp_record(
            data_referencia=(hoje - timedelta(days=2)).isoformat(),
            sono_min=450,
            fc_repouso=58.0,
        )

        resultado = import_zepp_data(data_dir, repo, days=3)

        assert resultado["status"] == "SUCESSO"
        assert resultado["records_read"] == 3
        assert resultado["records_inserted"] == 2
        assert resultado["records_rejected"] == 1

    def test_registro_com_qualquer_metrica_suportada_e_importado(
        self, repo: LongevityRepository, zepp_env: Path
    ):
        """Um registro com peso é aceito mesmo que não tenha passos, sono ou FC."""
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")

        hoje = date.today()
        # Registro com apenas peso — não tem campos essenciais → rejeitado
        hm.mock_records_by_date[hoje.isoformat()] = _make_zepp_record(
            data_referencia=hoje.isoformat(),
            passos=None,
            sono_min=None,
            fc_repouso=None,
            peso=78.5,
            imc=24.5,
        )

        resultado = import_zepp_data(data_dir, repo, days=1)

        assert resultado["status"] == "SUCESSO"
        assert resultado["records_read"] == 1
        assert resultado["records_inserted"] == 1
        assert resultado["records_rejected"] == 0
        assert repo.get_daily_metric_by_date(hoje.isoformat())["weight_kg"] == 78.5

    def test_ausencia_zepp_nao_substitui_hrv_de_outro_provedor_em_replay_offline(
        self, repo: LongevityRepository, zepp_env: Path
    ):
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"
        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")
        today = date.today()
        day = today.isoformat()
        repo.upsert_daily_metric({"date_ref": day, "hrv_ms": 48, "source": "GoogleHealth"})
        repo.save_daily_metric_quality([{
            "date_ref": day, "metric_key": "hrv_ms", "source": "GoogleHealth",
            "quality_status": "high", "sample_count": 1, "warnings": [],
        }])
        hm.mock_records_by_date[day] = _make_zepp_record(data_referencia=day, hrv=None)

        result = import_zepp_data(data_dir, repo, collect=False, fill_missing_only=True,
                                  start_date=today, end_date=today)

        assert result["status"] == "SUCESSO"
        current = repo.get_daily_metric_by_date(day)
        assert current["hrv_ms"] == 48
        assert current["source"] == "GoogleHealth"
        quality = next(item for item in repo.get_daily_metric_quality(day) if item["metric_key"] == "hrv_ms")
        assert quality["source"] == "GoogleHealth"

    def test_hypnograma_ancora_estagios_na_noite_anterior_e_preserva_codigo_desconhecido(
        self, tmp_path: Path
    ):
        zone = ZoneInfo("America/Sao_Paulo")
        start = int(datetime(2026, 8, 1, 23, 0, tzinfo=zone).timestamp())
        end = int(datetime(2026, 8, 2, 7, 0, tzinfo=zone).timestamp())
        summary = {"tz": "-10800", "slp": {
            "st": start, "ed": end, "stage": [
                {"mode": 5, "start": 1380, "stop": 1400},
                {"mode": 4, "start": 1401, "stop": 1439},
                {"mode": 8, "start": 1440, "stop": 1499},
                {"mode": 99, "start": 1500, "stop": 1504},
            ],
            "odd_stage": [1, 2],
        }}
        payload = {"data": [{
            "date_time": "2026-08-02", "device_id": "watch-1",
            "summary": base64.b64encode(json.dumps(summary).encode()).decode(),
        }]}
        path = tmp_path / "band_data.json"
        path.write_text(json.dumps(payload), encoding="utf-8")

        events = zepp_importer._sleep_events(tmp_path)
        assert len(events) == 1
        normalized = json.loads(events[0]["normalized_json"])
        assert [stage["stage"] for stage in normalized["stages"]] == ["deep", "light", "rem", "unknown"]
        assert normalized["stages"][0]["start_time"].startswith("2026-08-01T23:00:00-03:00")
        assert normalized["stages"][2]["start_time"].startswith("2026-08-02T00:00:00-03:00")
        assert normalized["stages"][3]["raw_mode"] == 99
        assert normalized["unparsed_stage_fields"] == {"odd_stage": [1, 2]}
        assert normalized["snapshot_sha256"]

    def test_log_pipeline_chamado(self, repo: LongevityRepository, zepp_env: Path):
        """Verifica que repo.log_pipeline_run() foi chamado com status correto."""
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")

        hoje = date.today()
        hm.mock_records_by_date[hoje.isoformat()] = _make_zepp_record(
            data_referencia=hoje.isoformat(), passos=9000
        )

        resultado = import_zepp_data(data_dir, repo, days=1)

        # Verifica no banco
        runs = repo.get_pipeline_runs(limit=5)
        runs_zepp = [r for r in runs if r["source"] == "Zepp"]
        assert len(runs_zepp) >= 1
        ultimo = runs_zepp[0]
        assert ultimo["status"] == "SUCESSO"


class TestResultContract:
    """Verifica que o contrato ImportResult é respeitado em todos os cenários."""

    CONTRACT_KEYS = {
        "records_read", "records_inserted", "records_rejected",
        "workouts_inserted",
        "source_path", "status", "summary",
        "exception_type", "exception_message",
    }


    def test_contrato_erro(self, repo: LongevityRepository):
        inexistente = Path("/tmp/nao_existe_zepp")
        resultado = import_zepp_data(inexistente, repo, days=1)

        assert set(resultado.keys()) == self.CONTRACT_KEYS
        assert resultado["status"] == "ERRO"
        assert resultado["exception_type"] == "MISSING_CONFIGURATION"

    def test_contrato_sucesso(self, repo: LongevityRepository, zepp_env: Path):
        data_dir = zepp_env / "zepp_data"
        scripts_dir = zepp_env / "scripts"

        sys.path.insert(0, str(scripts_dir))
        import importlib
        hm = importlib.import_module("health_metrics")

        hoje = date.today()
        hm.mock_records_by_date[hoje.isoformat()] = _make_zepp_record(
            data_referencia=hoje.isoformat(), passos=7000
        )

        resultado = import_zepp_data(data_dir, repo, days=1)

        assert set(resultado.keys()) == self.CONTRACT_KEYS
        assert resultado["status"] == "SUCESSO"
        assert resultado["exception_type"] is None
        assert resultado["exception_message"] is None


class TestZeppCloudFetch:
    def test_importer_invokes_fetch_without_legacy_workbook_processing(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        monkeypatch.delenv("ZEPP_ENABLED_OPTIONAL_STREAMS", raising=False)
        scripts_dir = tmp_path / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "zepp_cron.py").write_text("# fixture", encoding="utf-8")
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "metadata.json").write_text(
            json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "days": 7}),
            encoding="utf-8",
        )
        (data_dir / "band_data.json").write_text(json.dumps({"items": []}), encoding="utf-8")
        (data_dir / "heart_rate.json").write_text(json.dumps({"items": []}), encoding="utf-8")
        run_mock = mock.Mock(return_value=mock.Mock(returncode=0))
        monkeypatch.setattr(zepp_importer.subprocess, "run", run_mock)

        zepp_importer.run_zepp_cloud_fetch(scripts_dir)

        command = run_mock.call_args.args[0]
        assert command[1].endswith("zepp_cron.py")
        assert "--fetch-only" in command
        env = run_mock.call_args.kwargs["env"]
        assert env["ZEPP_ENABLED_OPTIONAL_STREAMS"] == "spo2_all,workout_details,food,lactate_threshold,charge_insight"

    def test_fetch_failure_reports_only_allowlisted_child_diagnostic(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        scripts_dir = tmp_path / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "zepp_cron.py").write_text("# fixture", encoding="utf-8")
        stderr = "ZEPP_SAFE_ERROR:fetch:TimeoutError\nAuthorization: Bearer private-value\n"
        monkeypatch.setattr(
            zepp_importer.subprocess,
            "run",
            mock.Mock(return_value=mock.Mock(returncode=1, stderr=stderr)),
        )

        with pytest.raises(zepp_importer.ZeppCloudFetchError) as caught:
            zepp_importer.run_zepp_cloud_fetch(scripts_dir)

        assert "etapa=fetch" in str(caught.value)
        assert "TimeoutError" in str(caught.value)
        assert "private-value" not in str(caught.value)

    def test_rejeita_coleta_com_exit_zero_sem_metadata_atualizado(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Um exit code 0 não é suficiente: a coleta deve realmente renovar o snapshot."""
        scripts_dir = tmp_path / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "zepp_cron.py").write_text("# fixture", encoding="utf-8")
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "metadata.json").write_text(
            json.dumps({"fetched_at": "2026-07-30T13:22:02+00:00", "days": 7}),
            encoding="utf-8",
        )

        monkeypatch.setattr(
            zepp_importer.subprocess,
            "run",
            mock.Mock(return_value=mock.Mock(returncode=0)),
        )

        with pytest.raises(zepp_importer.ZeppCloudFetchError, match="metadata"):
            zepp_importer.run_zepp_cloud_fetch(scripts_dir)

    def test_rejeita_metadata_recente_quando_fontes_primarias_falharam(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        scripts_dir = tmp_path / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "zepp_cron.py").write_text("# fixture", encoding="utf-8")
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "metadata.json").write_text(
            json.dumps({"fetched_at": datetime.now(timezone.utc).isoformat(), "days": 7}),
            encoding="utf-8",
        )
        for filename in ("band_data.json", "heart_rate.json"):
            (data_dir / filename).write_text(
                json.dumps({"error": "synthetic collector failure", "returncode": 1}),
                encoding="utf-8",
            )

        monkeypatch.setattr(
            zepp_importer.subprocess,
            "run",
            mock.Mock(return_value=mock.Mock(returncode=0)),
        )

        with pytest.raises(zepp_importer.ZeppCloudFetchError, match="fontes primárias"):
            zepp_importer.run_zepp_cloud_fetch(scripts_dir)


def test_sleep_events_v2_parses_real_naps_bed_window_and_latency(tmp_path: Path):
    zone = ZoneInfo("America/Sao_Paulo")
    start = int(datetime(2026, 8, 1, 23, 30, tzinfo=zone).timestamp())
    end = int(datetime(2026, 8, 2, 7, 0, tzinfo=zone).timestamp())
    summary = {
        "tz": "-10800",
        "slp": {
            "st": start, "ed": end, "dp": 80, "lt": 270, "dt": 90, "wk": 10,
            "obt": -45, "ebt": 430, "is": 15, "lb": 10, "rhr": 54,
            "stage": [{"mode": 4, "start": 1410, "stop": 1439}],
            "odd_stage": [{"mode": 4, "start": 840, "stop": 864}],
        },
    }
    payload = {"data": [{
        "date_time": "2026-08-02", "device_id": "watch-1",
        "summary": base64.b64encode(json.dumps(summary).encode()).decode(),
    }]}
    (tmp_path / "band_data.json").write_text(json.dumps(payload), encoding="utf-8")

    events = zepp_importer._sleep_events(tmp_path)
    assert len(events) == 1
    assert events[0]["parser_version"] == "2"
    norm = json.loads(events[0]["normalized_json"])
    assert norm["time_in_bed_min"] == 475
    assert norm["sleep_latency_min"] == 15
    assert norm["lingering_after_wake_min"] == 10
    assert norm["sleep_efficiency_pct"] == 92.6
    assert norm["sleep_rhr_bpm"] == 54
    assert norm["nap_count"] == 1
    assert norm["nap_minutes"] == 25
    assert norm["naps"][0]["stage"] == "light"
    assert norm["unparsed_stage_fields"] == {}


def test_food_events_unpacks_v2_samples_with_macro_units(tmp_path: Path):
    payload = {"items": [{
        "id": "bucket-1", "date": "2026-10-10", "timestamp": 1760097600000,
        "value": json.dumps({"samples": [{
            "foodLogId": "fl-1", "foodName": "Omelete Proteico",
            "mealType": "lunch", "mealtime": 1760108400000,
            "calories": 420, "protein": 32, "carbohydrate": 8, "fatTotal": 28,
        }]}),
    }]}
    (tmp_path / "food.json").write_text(json.dumps(payload), encoding="utf-8")

    events = zepp_importer._food_events(tmp_path)
    assert len(events) == 1
    norm = json.loads(events[0]["normalized_json"])["item"]
    assert norm["foodName"] == "Omelete Proteico"
    assert norm["calories_kcal"] == 420.0
    assert norm["protein_g"] == 32.0
    assert norm["carbohydrates_g"] == 8.0
    assert norm["fat_g"] == 28.0


def test_parse_zepp_workouts_rounds_te_expands_types_and_computes_strength_totals(tmp_path: Path):
    hist = {"data": {"summary": [
        {
            "trackid": "1760000000", "type": 52, "run_time": 2400, "calorie": 220, "te": 26,
            "strength_training_group": json.dumps([{"actionType": 6, "count": 10}]),
        },
        {"trackid": "1760090000", "type": 21, "run_time": 900, "calorie": 130, "te": 0},
    ]}}
    cols = ["0"] * 45
    cols[0], cols[1], cols[21], cols[22], cols[23], cols[28], cols[43] = "0", "35", "50", "10", "0", "6", "35000"
    details = {"items": [{"trackid": "1760000000", "sport_code": 52, "status": "complete",
                          "detail": {"data": {"trackid": "1760000000", "lap": ",".join(cols)}}}]}
    (tmp_path / "workout_history.json").write_text(json.dumps(hist), encoding="utf-8")
    (tmp_path / "workout_details.json").write_text(json.dumps(details), encoding="utf-8")

    workouts = zepp_importer.parse_zepp_workouts(tmp_path)
    by_id = {w["id"]: w for w in workouts}
    assert by_id["1760000000"]["training_effect"] == 26
    assert by_id["1760000000"]["sets_count"] == 1
    assert by_id["1760000000"]["reps_count"] == 10
    assert by_id["1760000000"]["volume_kg"] == 500.0
    assert by_id["1760090000"]["activity_type"] == "Pular Corda"
    assert by_id["1760090000"]["training_effect"] is None


def test_fill_missing_only_inserts_only_missing_health_data_points(repo: LongevityRepository, zepp_env: Path):
    data_dir = zepp_env / "zepp_data"
    scripts_dir = zepp_env / "scripts"
    sys.path.insert(0, str(scripts_dir))
    import importlib
    hm = importlib.import_module("health_metrics")

    today = date.today()
    day = today.isoformat()
    hm.mock_records_by_date[day] = {
        **_make_zepp_record(data_referencia=day),
        "hrv_rmssd_series": [(f"{day}T06:00:00+00:00", 55.0, "watch-1")],
    }
    first = import_zepp_data(data_dir, repo, collect=False, start_date=today, end_date=today)
    assert first["status"] == "SUCESSO"

    hm.mock_records_by_date[day]["hrv_rmssd_series"] = [
        (f"{day}T06:00:00+00:00", 99.0, "watch-1"),
        (f"{day}T06:01:00+00:00", 60.0, "watch-1"),
    ]
    second = import_zepp_data(data_dir, repo, collect=False, fill_missing_only=True, start_date=today, end_date=today)
    assert second["status"] == "SUCESSO"

    series = repo.get_zepp_series("hrv_rmssd.value", f"{day}T00:00:00", f"{day}T23:59:59")
    assert [p["value"] for p in series] == [55.0, 60.0]
