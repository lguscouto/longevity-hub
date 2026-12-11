"""Mede consultas da API e exportação do Hub usando somente dados sintéticos."""

from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta, timezone
import io
import json
import math
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc
from typing import TYPE_CHECKING
from unittest.mock import patch
import zipfile
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from httpx import Response
    from longevidade.db.repository import LongevityRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REFERENCE_DATE = date(2026, 2, 15)
TIMEZONE = "America/Sao_Paulo"
DAILY_ROWS = 91
MAX_SLEEP_NIGHTS = 28
SLEEP_MINUTES = 428
SLEEP_SAMPLE_INTERVAL = 5
SLEEP_SAMPLES = range(0, SLEEP_MINUTES, SLEEP_SAMPLE_INTERVAL)
SOURCE = "Cenário sintético Fase 0"
DEVICE = "relogio-sintetico"
EXPORT_PATH = "/api/reports/measurements-export"


def _seed_daily_metrics(repo: LongevityRepository) -> None:
    repo.upsert_user_profile({"timezone": TIMEZONE, "target_sleep_hours": 7})
    rows = []
    for offset in range(DAILY_ROWS):
        day = (REFERENCE_DATE - timedelta(days=offset)).isoformat()
        values = {
            "date_ref": day,
            "source": SOURCE,
            "steps": 5000 + offset * 73 % 3000,
            "sleep_minutes": 420,
            "rhr_bpm": 60 + offset % 5,
            "hrv_ms": 40 + offset % 9,
            "hrv_method": "RMSSD_mean",
        }
        quality = [
            {
                "date_ref": day, "metric_key": key, "source": SOURCE, "device_id": DEVICE,
                "method": method, "quality_status": "high", "coverage_pct": 100, "sample_count": 1,
            }
            for key, method in (
                ("steps", "daily_steps"), ("sleep_minutes", "sleep_duration_daily"),
                ("rhr_bpm", "rhr_daily"), ("hrv_ms", "RMSSD_mean"),
            )
        ]
        rows.append((values, quality))
    repo.upsert_daily_metrics_batch(rows)


def _seed_raw_data(repo: LongevityRepository, row_count: int) -> int:
    streams = (("hrv_rmssd.value", "ms", 42), ("heart_rate_band.value", "bpm", 62))
    night_size = len(streams) * len(SLEEP_SAMPLES)
    night_count = min(MAX_SLEEP_NIGHTS, row_count // night_size)
    raw_device = json.dumps({"device_id": DEVICE})
    local_zone = ZoneInfo(TIMEZONE)
    events = []
    points = []
    for offset in range(night_count):
        day = REFERENCE_DATE - timedelta(days=offset)
        start = datetime.combine(day - timedelta(days=1), time(23), local_zone)
        end = start + timedelta(minutes=SLEEP_MINUTES)
        episode = {
            "start_time": start.isoformat(), "end_time": end.isoformat(),
            "minutes": {"deep": 80, "light": 235, "rem": 105, "awake": 8},
        }
        events.append({
            "id": f"noite-sintetica-{day}", "event_type": "sleep_episode", "device_id": DEVICE,
            "start_time": episode["start_time"], "end_time": episode["end_time"],
            "normalized_json": json.dumps(episode),
        })
        points.extend(
            {
                "id": f"{stream}-{day}-{minute}", "provider": "zepp", "data_type": stream,
                "source": SOURCE, "start_time": (start + timedelta(minutes=minute)).isoformat(),
                "value": baseline + offset % 5, "unit": unit, "raw_json": raw_device,
            }
            for stream, unit, baseline in streams for minute in SLEEP_SAMPLES
        )
    repo.upsert_zepp_events(events)
    repo.insert_health_data_points(points)

    background_rows = row_count - len(points)
    background_end = datetime.combine(REFERENCE_DATE, time(), timezone.utc)
    for first in range(0, background_rows, 2000):
        repo.insert_health_data_points([
            {
                "id": f"passos-sinteticos-{index}", "provider": "google_health", "data_type": "steps",
                "source": SOURCE, "start_time": (background_end - timedelta(minutes=index)).isoformat(),
                "value": index % 200, "unit": "count", "raw_json": raw_device,
            }
            for index in range(first, min(first + 2000, background_rows))
        ])
    return night_count


def _get_ok(client: TestClient, path: str) -> Response:
    response = client.get(path)
    if response.status_code != 200:
        raise RuntimeError(f"{path} retornou HTTP {response.status_code}")
    return response


def _measure_endpoint(client: TestClient, path: str, samples: int) -> dict:
    _get_ok(client, path)
    timings_ms = []
    for _ in range(samples):
        start = perf_counter()
        response = _get_ok(client, path)
        timings_ms.append((perf_counter() - start) * 1000)
    p95 = sorted(timings_ms)[math.ceil(samples * 0.95) - 1]
    return {
        "status_code": response.status_code,
        "samples": samples,
        "median_ms": round(median(timings_ms), 3),
        "p95_ms": round(p95, 3),
        "payload_bytes": len(response.content),
    }


def _measure_export(client: TestClient, samples: int, expected_points: int) -> dict:
    result = _measure_endpoint(client, EXPORT_PATH, samples)
    tracemalloc.start()
    try:
        response = _get_ok(client, EXPORT_PATH)
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        records = manifest["records"]
        for table, expected in (("daily_metrics", DAILY_ROWS), ("health_data_points", expected_points)):
            if records[table] != expected or len(json.loads(archive.read(f"{table}.json"))) != expected:
                raise RuntimeError(f"Volume inesperado de {table} na exportação sintética")
    return {**result, "peak_tracemalloc_bytes": peak_bytes, "exported_records": records}


def _isolated_app_paths(runtime: Path, db_path: Path) -> dict[str, Path]:
    integrations = runtime / "integrations"
    for name in ("google", "zepp"):
        (integrations / name / "data").mkdir(parents=True)
    data = runtime / "data"
    return {
        "BASE_DIR": runtime, "DATA_DIR": data, "DEFAULT_DB_PATH": db_path, "DB_PATH": db_path,
        "INTEGRATIONS_DIR": integrations, "ZEPP_DIR": integrations / "zepp",
        "ZEPP_DATA_DIR": integrations / "zepp" / "data", "ZEPP_SCRIPTS_DIR": integrations / "zepp" / "scripts",
        "GOOGLE_DIR": integrations / "google", "GOOGLE_DATA_DIR": integrations / "google" / "data",
        "GOOGLE_HEALTH_DATA_DIR": integrations / "google" / "data",
        "GOOGLE_SCRIPTS_DIR": integrations / "google" / "scripts",
    }


def _run(runtime: Path, samples: int, raw_points: int) -> dict:
    db_path = runtime / "data" / "longevity.sqlite3"
    environment = {
        "LONGEVIDADE_ENV_FILE": "0", "LONGEVIDADE_DB_PATH": str(db_path),
        "HERMES_HOME": str(runtime), "LONGEVIDADE_OWNER_USERNAME": "owner",
        "TEMP": str(runtime), "TMP": str(runtime), "TMPDIR": str(runtime),
        # Use the synchronous startup path already exercised by the repository fixtures.
        "PYTEST_CURRENT_TEST": "synthetic-evolution-benchmark",
    }
    with patch.dict(os.environ, environment, clear=True):
        import keyring
        from fastapi.testclient import TestClient

        from backend.app import config
        from longevidade.db.repository import LongevityRepository

        with (
            patch.multiple(config, **_isolated_app_paths(runtime, db_path)),
            patch.multiple(keyring, get_password=lambda *_: None, set_password=lambda *_: None,
                           delete_password=lambda *_: None),
            patch("tempfile.tempdir", str(runtime)),
            patch("socket.getaddrinfo", side_effect=RuntimeError("Rede bloqueada no benchmark sintético")),
            patch("subprocess.Popen", side_effect=RuntimeError("Subprocesso bloqueado no benchmark sintético")),
        ):
            from backend.app.access import OWNER_COOKIE, get_owner_username, hash_session_token
            from backend.app.main import app

            # No Windows, o portal ASGI abre um par de sockets local ao iniciar.
            # Bloqueie conexões reais durante a medição, depois que o portal estiver pronto.
            with (
                TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as client,
                patch("socket.socket.connect", side_effect=RuntimeError("Rede bloqueada no benchmark sintético")),
                patch("socket.socket.connect_ex", side_effect=RuntimeError("Rede bloqueada no benchmark sintético")),
            ):
                repo = LongevityRepository(config.get_db_path())
                token = "sessao-sintetica-fase-0"
                expires_at = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
                repo.create_auth_session(hash_session_token(token), "owner", get_owner_username(), expires_at)
                client.cookies.set(OWNER_COOKIE, token)
                _seed_daily_metrics(repo)
                nights = _seed_raw_data(repo, raw_points)
                reference = REFERENCE_DATE.isoformat()
                metrics_path = f"/api/metrics?start_date={reference}&end_date={reference}"
                day_path = f"/api/dashboard/day?date_ref={reference}"
                results = {
                    "environment": {
                        "transport": "FastAPI TestClient / ASGI em processo",
                        "python": sys.version.split()[0],
                        "date_ref": reference,
                        "daily_metrics": DAILY_ROWS,
                        "raw_points": raw_points,
                        "sleep_nights": nights,
                        "warmup_per_endpoint": 1,
                    },
                    "metrics_day": _measure_endpoint(client, metrics_path, samples),
                    "dashboard_day": _measure_endpoint(client, day_path, samples),
                    "measurements_export": _measure_export(client, samples, raw_points),
                }
                return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=10, help="Requisições medidas por rota (1 a 100).")
    parser.add_argument("--raw-points", type=int, default=5000, help="Pontos brutos gerados (1 a 100000).")
    args = parser.parse_args()
    if not 1 <= args.samples <= 100:
        parser.error("--samples deve estar entre 1 e 100")
    if not 1 <= args.raw_points <= 100_000:
        parser.error("--raw-points deve estar entre 1 e 100000")

    sys.path[:0] = [str(PROJECT_ROOT), str(PROJECT_ROOT / "src")]
    build = PROJECT_ROOT / "build"
    build.mkdir(exist_ok=True)
    if build.resolve() != build:
        raise RuntimeError("O diretório build precisa estar dentro do checkout")
    with TemporaryDirectory(prefix="evolution-benchmark-", dir=build) as directory:
        results = _run(Path(directory), args.samples, args.raw_points)
    print(json.dumps(results, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
