"""
Importador de dados do projeto Zepp para o banco do Longevidade.
Aciona a coleta da nuvem Amazfit/Zepp e lê os snapshots diários.

Retorna um dicionário estruturado (ImportResult) com diagnóstico completo:
  - records_read: registros encontrados nos arquivos de origem
  - records_inserted: registros efetivamente upsertados no banco
  - records_rejected: registros ignorados (sem dados úteis)
  - source_path: caminho do diretório de dados utilizado
  - status: "SUCESSO" | "ERRO" | "AVISO"
  - summary: descrição textual resumida
  - exception_type: tipo da exceção (None em caso de sucesso)
  - exception_message: mensagem da exceção (None em caso de sucesso)
"""

from __future__ import annotations

import base64
import json
import hashlib
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict
from zoneinfo import ZoneInfo

from longevidade.metrics.catalog import METRICS_CATALOG
from longevidade.metrics.provenance import measurement_time
from longevidade.metrics.nightly_observations import select_zepp_rmssd, zepp_rmssd_device

from longevidade.db.repository import LongevityRepository
from longevidade.ingestion.zepp_workout_decoder import (
    decode_zepp_strength_workout,
    decode_zepp_workout_detail,
)

APP_TIMEZONE_NAME = os.environ.get("APP_TIMEZONE", os.environ.get("ZEPP_TIMEZONE", "America/Sao_Paulo"))
try:
    APP_TIMEZONE = ZoneInfo(APP_TIMEZONE_NAME)
except Exception:
    APP_TIMEZONE = timezone.utc

ZEPP_STREAMS = (
    "band_data", "heart_rate", "training_load", "weight", "vo2_max", "temperature", "hrv", "readiness",
    "stress", "body_battery", "all_day_stress", "spo2", "spo2_all", "spo2_odi", "spo2_osa", "respiratory",
    "blood_pressure", "pai", "lactate_threshold", "charge_insight", "workout_history", "workout_details", "food",
)

ZEPP_DAILY_PARSER_VERSION = "zepp-daily-v1"
_METRIC_SNAPSHOT_STREAM = {
    "hrv_ms": "hrv", "rhr_bpm": "band_data", "avg_hr_bpm": "band_data",
    "steps": "band_data", "calories": "workout_history", "sleep_minutes": "band_data",
    "sleep_deep_min": "band_data", "sleep_light_min": "band_data", "sleep_rem_min": "band_data",
    "sleep_awake_min": "band_data", "sleep_score": "band_data", "sleep_awakenings": "band_data",
    "sleep_time_in_bed_min": "band_data", "sleep_latency_min": "band_data",
    "sleep_lingering_min": "band_data", "sleep_efficiency_pct": "band_data",
    "nap_minutes": "band_data", "nap_count": "band_data", "daily_distance_m": "band_data",
    "weight_kg": "weight", "bmi": "weight", "spo2_avg_pct": "spo2", "spo2_min_pct": "spo2",
    "spo2_max_pct": "spo2", "spo2_measurement_count": "spo2", "spo2_odi_index": "spo2_odi",
    "spo2_osa_decrease_pct": "spo2_osa", "respiratory_rate_rpm": "respiratory",
    "pai_score": "pai", "pai_daily": "pai", "pai_total": "pai", "readiness_score": "readiness",
    "vo2_max": "vo2_max", "skin_temp_delta_c": "temperature", "body_battery_start": "body_battery",
    "body_battery_end": "body_battery", "stress_samples": "stress", "all_day_stress_samples": "all_day_stress",
    "all_day_stress_summary_json": "all_day_stress", "systolic_bp": "blood_pressure",
    "diastolic_bp": "blood_pressure", "training_load_daily": "training_load",
    "training_load_rolling": "training_load", "training_load_optimal_min": "training_load",
    "training_load_optimal_max": "training_load", "workout_count": "workout_history",
    "workout_duration_min": "workout_history",
}
_METRIC_SERIES = {
    "hrv_ms": "hrv_rmssd_series", "rhr_bpm": "heart_rate_band_series", "avg_hr_bpm": "heart_rate_band_series",
    "respiratory_rate_rpm": "respiratory_rate_series", "body_battery_start": "body_battery_series",
    "body_battery_end": "body_battery_series", "all_day_stress_samples": "all_day_stress_series",
}
_METRIC_METHOD = {
    "spo2_avg_pct": "valid_sample_mean", "spo2_min_pct": "valid_sample_minimum",
    "spo2_max_pct": "valid_sample_maximum", "body_battery_start": "first_observed_sample",
    "body_battery_end": "last_observed_sample", "vo2_max": "latest_available_record",
}
_SERIES_SNAPSHOT_STREAM = {
    "hrv_rmssd": "hrv", "heart_rate_band": "band_data", "heart_rate_event": "heart_rate",
    "respiratory_rate": "respiratory", "body_battery": "body_battery", "all_day_stress": "all_day_stress",
}


def _snapshot_references(data_dir: Path) -> dict[str, str]:
    """Resolve stream names to the SHA-256 recorded in the active manifest."""
    manifest: dict[str, Any] = {}
    try:
        metadata = json.loads((data_dir / "metadata.json").read_text(encoding="utf-8"))
        manifest_name = metadata.get("manifest") if isinstance(metadata, dict) else None
        manifest_path = data_dir / manifest_name if isinstance(manifest_name, str) else data_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError):
        pass
    result = {}
    files = manifest.get("files", []) if isinstance(manifest, dict) else []
    for item in files if isinstance(files, list) else []:
        if not isinstance(item, dict):
            continue
        name, digest = item.get("filename"), item.get("sha256")
        if isinstance(name, str) and isinstance(digest, str) and len(digest) == 64:
            result[name.removesuffix(".json")] = f"sha256:{digest}"
    return result


def _metric_device_id(record: dict[str, Any], metric_key: str) -> str | None:
    series_key = _METRIC_SERIES.get(metric_key)
    if metric_key in {"rhr_bpm", "avg_hr_bpm"} and not record.get(series_key or ""):
        series_key = "heart_rate_event_series"
    samples = record.get(series_key) if series_key else None
    devices = {str(sample[2]) for sample in samples if isinstance(sample, (tuple, list)) and len(sample) > 2 and sample[2] is not None} if isinstance(samples, list) else set()
    if metric_key == "hrv_ms":
        devices = {zepp_rmssd_device(device) for device in devices}
    return next(iter(devices)) if len(devices) == 1 else None


class ZeppCloudFetchError(RuntimeError):
    """A coleta remota terminou sem produzir um snapshot confiável para importar."""


def _validate_fresh_metadata(data_dir: Path, max_age_minutes: int = 15) -> None:
    """Garante que o cron atualizou um metadata recente, não só retornou exit 0."""
    metadata_path = data_dir / "metadata.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ZeppCloudFetchError("a coleta não gerou um metadata Zepp válido") from exc

    status_val = str(metadata.get("status", "")).upper()
    error_val = str(metadata.get("error", "")).upper()
    if (
        "AUTH_ERROR" in status_val
        or "AUTH_ERROR" in error_val
        or metadata.get("error_code") in (401, 403)
        or metadata.get("status_code") in (401, 403)
        or metadata.get("auth_error")
    ):
        raise ZeppCloudFetchError(
            "Token Zepp expirado ou não autorizado (401/403). Por favor, renove o token nas configurações do Zepp."
        )

    try:
        raw_fetched_at = str(metadata["fetched_at"])
        fetched_at = datetime.fromisoformat(raw_fetched_at.replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError) as exc:
        raise ZeppCloudFetchError("a coleta não gerou um metadata Zepp válido") from exc


    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - fetched_at.astimezone(timezone.utc)
    if age > timedelta(minutes=max_age_minutes):
        raise ZeppCloudFetchError("a coleta terminou sem atualizar o metadata Zepp")
    if age < timedelta(minutes=-5):
        raise ZeppCloudFetchError("o metadata Zepp possui horário futuro inválido")


def _validate_primary_snapshot_sources(data_dir: Path) -> None:
    """Recusa um cron que gravou apenas erros nas fontes de passos/sono e FC."""
    failed_sources: list[str] = []
    for filename in ("band_data.json", "heart_rate.json"):
        path = data_dir / filename
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            failed_sources.append(filename)
            continue
        if isinstance(payload, dict) and payload.get("error"):
            failed_sources.append(filename)

    if len(failed_sources) == 2:
        raise ZeppCloudFetchError(
            "a coleta Zepp falhou nas fontes primárias de passos/sono e frequência cardíaca"
        )


def _mark_stream_fetch_failure(repo: LongevityRepository, error_code: str) -> None:
    """Expose a failed attempt while retaining each stream's last success and coverage."""
    try:
        previous = {item["stream"]: item for item in repo.get_zepp_sync_state()}
    except Exception:
        previous = {}
    fetched_at = datetime.now(timezone.utc).isoformat()
    for stream in ZEPP_STREAMS:
        old = previous.get(stream, {})
        try:
            repo.upsert_zepp_sync_state({
                "stream": stream, "window_start": old.get("window_start"), "window_end": old.get("window_end"),
                "cursor": old.get("cursor"), "status": "error", "fetched_at": fetched_at,
                "last_success_at": old.get("last_success_at"), "parser_version": "1", "received_count": 0, "accepted_count": 0,
                "rejected_count": 0, "duplicate_count": 0, "error_code": error_code,
            })
        except Exception:
            continue


def run_zepp_cloud_fetch(
    zepp_scripts_dir: Path,
    timeout_seconds: int = 600,
    days: int | None = None,
    full: bool = False,
) -> None:
    """Atualiza os snapshots Zepp e só retorna quando o processo terminou.

    A importação que ocorria após disparar uma thread relia o snapshot anterior
    e declarava sucesso. O Sync agora espera a coleta terminar antes de abrir os
    JSONs locais.
    """
    cron_script = zepp_scripts_dir / "zepp_cron.py"
    if not cron_script.is_file():
        # Fixtures/offline podem fornecer apenas health_metrics.py. Em produção,
        # zepp_cron.py existe e a coleta ocorre obrigatoriamente antes do import.
        return

    cmd = [sys.executable, str(cron_script), "--fetch-only"]
    if full:
        cmd.append("--full")
    if days is not None:
        cmd.extend(["--days", str(days)])

    try:
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env.setdefault(
            "ZEPP_ENABLED_OPTIONAL_STREAMS",
            "spo2_all,workout_details,food,lactate_threshold,charge_insight",
        )
        if days is not None:
            env["ZEPP_DAYS"] = str(days)
        completed = subprocess.run(
            cmd,
            cwd=str(zepp_scripts_dir.parent),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ZeppCloudFetchError(
            f"a coleta Zepp excedeu o limite de {timeout_seconds} segundos"
        ) from exc
    except OSError as exc:
        raise ZeppCloudFetchError("não foi possível iniciar a coleta Zepp") from exc

    if completed.returncode != 0:
        # Only consume the child's explicit allowlisted marker. Never copy its
        # stderr or exception text into pipeline logs or the UI.
        safe_detail = None
        for line in str(getattr(completed, "stderr", "") or "").splitlines():
            parts = line.strip().split(":", 2)
            if len(parts) == 3 and parts[0] == "ZEPP_SAFE_ERROR":
                stage, exception_name = parts[1], parts[2]
                valid_name = exception_name.replace("_", "").isalnum()
                if stage in {"config", "fetch"} and valid_name:
                    safe_detail = f" (etapa={stage}, tipo={exception_name})"
                    break
        raise ZeppCloudFetchError(
            f"a coleta Zepp terminou com código {completed.returncode}{safe_detail or ''}"
        )

    data_dir = zepp_scripts_dir.parent / "data"
    _validate_fresh_metadata(data_dir)
    _validate_primary_snapshot_sources(data_dir)


def get_workout_duration_seconds(workout: dict[str, Any]) -> int | float | None:
    """Extrai a duração do treino em segundos de forma normalizada."""
    for key in ("duration_min", "duration_minutes"):
        val = workout.get(key)
        try:
            if val is not None and float(val) > 0:
                return float(val) * 60.0
        except (TypeError, ValueError):
            pass
    for key in ("run_time", "runtime", "duration", "durationTime", "totalTime", "total_time"):
        val = workout.get(key)
        try:
            if val is not None and float(val) > 0:
                return float(val)
        except (TypeError, ValueError):
            pass
    return None


ZEPP_TYPE_NAMES: dict[int, str] = {
    1: "Corrida",
    6: "Caminhada",
    7: "Corrida em Trilha",
    8: "Esteira",
    9: "Ciclismo",
    10: "Ciclismo Indoor",
    12: "Natação",
    14: "Natação em Piscina",
    15: "Natação em Águas Abertas",
    16: "Elíptico",
    18: "Futebol",
    21: "Pular Corda",
    22: "Trilha",
    23: "Remo Indoor",
    24: "Treino Indoor",
    40: "Outro",
    49: "HIIT",
    50: "Treino de Core",
    52: "Treino Força",
    53: "Aeróbico",
    54: "Alongamento",
    60: "Yoga",
    61: "Pilates",
    62: "Taekwondo",
    64: "Cross Training",
    65: "Tênis",
    67: "Badminton",
    68: "Basquete",
    224: "Trilha",
}


def _map_workout_category(activity_type: int) -> str:
    if activity_type in (1, 7, 8):
        return "Corrida"
    if activity_type in (9, 10):
        return "Ciclismo"
    if activity_type in (52, 49, 50, 64):
        return "Treino Força"
    if activity_type in (6, 22, 224):
        return "Caminhada"
    if activity_type in (12, 14, 15):
        return "Natação"
    return "Outros"


def parse_zepp_workouts(data_dir: Path | str, since_date: str | date | None = None) -> list[dict[str, Any]]:
    """Extrai e normaliza treinos individuais de workout_history.json."""
    data_path = Path(data_dir)
    history_path = data_path / "workout_history.json"
    if not history_path.is_file():
        return []

    try:
        payload = json.loads(history_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []

    if not isinstance(payload, dict):
        return []

    detail_by_track: dict[str, Any] = {}
    try:
        details_payload = json.loads((data_path / "workout_details.json").read_text(encoding="utf-8"))
        for detail_item in details_payload.get("items", []):
            if isinstance(detail_item, dict) and detail_item.get("trackid") is not None:
                detail_by_track[str(detail_item["trackid"])] = detail_item.get("detail")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        pass

    data = payload.get("data")
    summaries = data.get("summary") if isinstance(data, dict) else None
    if not isinstance(summaries, list):
        return []

    workouts: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    since_date_str = str(since_date)[:10] if since_date is not None else None

    for item in summaries:
        if not isinstance(item, dict):
            continue

        raw_id = item.get("trackid")
        if raw_id is None:
            continue
        track_id = str(raw_id).strip()
        if not track_id or track_id in seen_ids:
            continue

        timestamp = None
        try:
            ts_val = int(float(track_id))
            if ts_val > 0:
                timestamp = int(ts_val / 1000) if ts_val > 1e11 else ts_val
        except (TypeError, ValueError):
            pass

        if timestamp is None:
            for key in ("createTime", "create_time", "end_time", "endTime"):
                val = item.get(key)
                try:
                    if val is not None and float(val) > 0:
                        ts_val = int(float(val))
                        timestamp = int(ts_val / 1000) if ts_val > 1e11 else ts_val
                        break
                except (TypeError, ValueError):
                    pass

        if timestamp is None or timestamp <= 0:
            continue

        try:
            local_dt = datetime.fromtimestamp(timestamp, timezone.utc).astimezone(APP_TIMEZONE)
            workout_date = local_dt.date().isoformat()
            workout_time = local_dt.strftime("%H:%M")
        except (TypeError, ValueError, OSError):
            continue

        if since_date_str and workout_date < since_date_str:
            continue

        try:
            type_code = int(float(item.get("type", 0)))
        except (TypeError, ValueError):
            type_code = 0

        category = _map_workout_category(type_code)
        activity_type = ZEPP_TYPE_NAMES.get(type_code, f"Tipo {type_code}")

        dur_sec = get_workout_duration_seconds(item)
        duration_min = round(float(dur_sec) / 60.0, 1) if dur_sec is not None and float(dur_sec) > 0 else 0.0

        try:
            dis_val = float(item.get("dis") or 0.0)
            distance_km = round(dis_val / 1000.0, 2) if dis_val > 0 else 0.0
        except (TypeError, ValueError):
            distance_km = 0.0

        try:
            calories = int(round(float(item.get("calorie") or 0)))
        except (TypeError, ValueError):
            calories = 0

        try:
            avg_hr_raw = float(item.get("avg_heart_rate") or 0)
            avg_hr = int(round(avg_hr_raw)) if avg_hr_raw > 0 else None
        except (TypeError, ValueError):
            avg_hr = None

        try:
            max_hr_raw = float(item.get("max_heart_rate") or 0)
            max_hr = int(round(max_hr_raw)) if max_hr_raw > 0 else None
        except (TypeError, ValueError):
            max_hr = None

        try:
            te_raw = float(item.get("te") or -1)
            training_effect = int(round(te_raw)) if te_raw > 0 else None
        except (TypeError, ValueError):
            training_effect = None

        try:
            step_raw = float(item.get("total_step") or 0)
            steps = int(step_raw) if step_raw > 0 else None
        except (TypeError, ValueError):
            steps = None

        city = str(item.get("city") or "")
        device = str(item.get("bind_device") or item.get("source") or "").replace(".huami.com", "").replace("run.", "")

        seen_ids.add(track_id)
        workout_payload = dict(item)
        if track_id in detail_by_track:
            workout_payload["detail"] = detail_by_track[track_id]
        strength_summary = (
            decode_zepp_strength_workout(workout_payload, None, data_dir=data_path)
            if type_code == 52
            else None
        )
        workout_entry: dict[str, Any] = {
            "id": track_id,
            "workout_date": workout_date,
            "workout_time": workout_time,
            "category": category,
            "activity_type": activity_type,
            "duration_min": duration_min,
            "calories": calories,
            "distance_km": distance_km,
            "avg_hr": avg_hr,
            "max_hr": max_hr,
            "training_effect": training_effect,
            "steps": steps,
            "city": city,
            "device": device,
            "raw_json": json.dumps(workout_payload, ensure_ascii=False),
            "source": "Zepp",
        }
        if strength_summary:
            if strength_summary.get("total_volume_kg") is not None:
                workout_entry["volume_kg"] = float(strength_summary["total_volume_kg"])
            if strength_summary.get("total_sets"):
                workout_entry["sets_count"] = int(strength_summary["total_sets"])
            if strength_summary.get("total_reps"):
                workout_entry["reps_count"] = int(strength_summary["total_reps"])
        workouts.append(workout_entry)

    return sorted(workouts, key=lambda w: (w["workout_date"], w["workout_time"], w["id"]), reverse=True)


def _normalize_food_sample(sample: dict[str, Any], bucket: dict[str, Any]) -> dict[str, Any]:
    """Normaliza uma refeição de `value.samples[]` do endpoint `/v2/users/me/events?eventType=Food`."""
    normalized = dict(sample)
    if sample.get("foodName") and not normalized.get("name"):
        normalized["name"] = sample["foodName"]
    if sample.get("mealType") and not normalized.get("meal_type"):
        normalized["meal_type"] = sample["mealType"]
    macro_specs = (
        (("calories", "kcal"), "calories_kcal", 1.0, 20000.0),
        (("protein", "proteins"), "protein_g", 0.0, 1000.0),
        (("fatTotal", "fat", "fats"), "fat_g", 0.0, 1000.0),
        (("carbohydrate", "carbohydrates", "carbs"), "carbohydrates_g", 0.0, 2000.0),
        (("fiber",), "fiber_g", 0.0, 1000.0),
    )
    for src_keys, dst_key, min_v, max_v in macro_specs:
        if normalized.get(dst_key) is not None:
            continue
        for k in src_keys:
            raw_val = sample.get(k)
            if isinstance(raw_val, bool) or raw_val is None:
                continue
            try:
                num = float(raw_val)
            except (TypeError, ValueError):
                continue
            if num == num and min_v <= num <= max_v:
                normalized[dst_key] = round(num, 2)
                break
    if not normalized.get("date") and bucket.get("date"):
        normalized["date"] = bucket["date"]
    return normalized


def _food_events(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "food.json"
    try:
        raw_snapshot = path.read_bytes()
        payload = json.loads(raw_snapshot.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    snapshot_hash = hashlib.sha256(raw_snapshot).hexdigest()
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return []
    events = []
    for item in items:
        if not isinstance(item, dict):
            continue
        raw_value = item.get("value")
        parsed_value: dict[str, Any] | None = None
        if isinstance(raw_value, dict):
            parsed_value = raw_value
        elif isinstance(raw_value, str) and raw_value.strip().startswith("{"):
            try:
                loaded = json.loads(raw_value)
                if isinstance(loaded, dict):
                    parsed_value = loaded
            except json.JSONDecodeError:
                parsed_value = None

        samples = parsed_value.get("samples") if isinstance(parsed_value, dict) else None
        if isinstance(samples, list) and samples:
            for idx, sample in enumerate(samples):
                if not isinstance(sample, dict):
                    continue
                meal_item = _normalize_food_sample(sample, item)
                raw = json.dumps(meal_item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                raw_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
                external_id = (
                    meal_item.get("foodLogId")
                    or meal_item.get("id")
                    or f"{item.get('id') or item.get('timestamp') or snapshot_hash}_{idx}_{raw_hash[:12]}"
                )
                event_id = hashlib.sha256(f"food|{external_id}".encode("utf-8")).hexdigest()
                stamp = meal_item.get("mealtime") or meal_item.get("timestamp") or item.get("timestamp") or item.get("createTime")
                start_time = _event_time(stamp) or (_event_time(f"{meal_item['date']}T12:00:00-03:00") if meal_item.get("date") else None)
                normalized = json.dumps({"schema_version": 2, "item": meal_item, "snapshot_sha256": snapshot_hash}, ensure_ascii=False, sort_keys=True)
                events.append({
                    "id": event_id, "event_type": "nutrition",
                    "device_id": meal_item.get("deviceId") or item.get("deviceId"),
                    "start_time": start_time, "end_time": start_time, "normalized_json": normalized,
                    "raw_hash": raw_hash, "parser_version": "2",
                })
            continue

        raw = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        raw_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        external_id = item.get("id") or item.get("mealId") or raw_hash
        event_id = hashlib.sha256(f"food|{external_id}".encode("utf-8")).hexdigest()
        stamp = item.get("timestamp") or item.get("createTime") or item.get("time")
        start_time = _event_time(stamp)
        normalized = json.dumps({"schema_version": 1, "item": item, "snapshot_sha256": snapshot_hash}, ensure_ascii=False, sort_keys=True)
        events.append({"id": event_id, "event_type": "nutrition", "device_id": item.get("deviceId"),
                       "start_time": start_time, "end_time": start_time, "normalized_json": normalized,
                       "raw_hash": raw_hash, "parser_version": "1"})
    return events


def _timestamp_iso(value: Any) -> str | None:
    try:
        numeric = float(value)
        if numeric <= 0:
            return None
        if numeric > 10_000_000_000:
            numeric /= 1000
        return datetime.fromtimestamp(numeric, APP_TIMEZONE).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _event_time(value: Any) -> str | None:
    if isinstance(value, str):
        text = value.strip()
        try:
            float(text)
        except ValueError:
            return text if "-" in text or "T" in text else None
        return _timestamp_iso(text)
    return _timestamp_iso(value)


def _sleep_stage_timeline(sleep: dict[str, Any], summary: dict[str, Any], wake_day: str) -> list[dict[str, Any]]:
    """Decode Zepp's minute-indexed band stages without inventing unknown codes."""
    stages = sleep.get("stage")
    try:
        offset_seconds = int(float(summary.get("tz")))
        local_day = date.fromisoformat(wake_day[:10])
    except (TypeError, ValueError):
        return []
    if not isinstance(stages, list) or not stages or abs(offset_seconds) > 18 * 60 * 60:
        return []
    fixed_zone = timezone(timedelta(seconds=offset_seconds))
    wake_midnight = datetime.combine(local_day, datetime.min.time(), tzinfo=fixed_zone)

    def build(anchor: datetime) -> list[dict[str, Any]]:
        result = []
        for segment in stages:
            if not isinstance(segment, dict):
                continue
            mode, start, stop = segment.get("mode"), segment.get("start"), segment.get("stop")
            if isinstance(mode, bool) or not isinstance(mode, (int, float)):
                continue
            if isinstance(start, bool) or isinstance(stop, bool) or not isinstance(start, (int, float)) or not isinstance(stop, (int, float)):
                continue
            if start < 0 or stop < start or stop - start > 48 * 60:
                continue
            mode = int(mode)
            stage_name = {4: "light", 5: "deep", 7: "awake", 8: "rem", 11: "rem"}.get(mode, "unknown")
            start_at = anchor + timedelta(minutes=int(start))
            end_at = anchor + timedelta(minutes=int(stop) + 1)
            result.append({"stage": stage_name, "start_time": start_at.isoformat(), "end_time": end_at.isoformat(),
                           "raw_mode": mode if stage_name == "unknown" else None})
        return result

    start_time = _event_time(sleep.get("st"))
    end_time = _event_time(sleep.get("ed"))
    try:
        session_start = datetime.fromisoformat(start_time) if start_time else None
        session_end = datetime.fromisoformat(end_time) if end_time else None
    except ValueError:
        session_start = session_end = None
    prior_midnight = wake_midnight - timedelta(days=1)
    prior_stages = build(prior_midnight)
    if session_start is None or session_end is None or session_end <= session_start:
        return prior_stages
    same_day_stages = build(wake_midnight)

    def overlap_seconds(values: list[dict[str, Any]]) -> float:
        total = 0.0
        for item in values:
            stage_start = datetime.fromisoformat(item["start_time"])
            stage_end = datetime.fromisoformat(item["end_time"])
            total += max(0.0, (min(stage_end, session_end) - max(stage_start, session_start)).total_seconds())
        return total

    return same_day_stages if overlap_seconds(same_day_stages) > overlap_seconds(prior_stages) else prior_stages


def _sleep_events(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "band_data.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    entries = payload.get("data", []) if isinstance(payload, dict) else []
    if not isinstance(entries, list):
        return []
    try:
        snapshot_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        snapshot_hash = None
    events = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("summary"), str):
            continue
        try:
            summary = json.loads(base64.b64decode(entry["summary"], validate=True).decode("utf-8"))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        sleep = summary.get("slp") if isinstance(summary, dict) else None
        if not isinstance(sleep, dict):
            continue
        day = str(entry.get("date_time") or entry.get("date") or entry.get("dayId") or "")[:10]
        start_time, end_time = _timestamp_iso(sleep.get("st")), _timestamp_iso(sleep.get("ed"))
        raw_hash = hashlib.sha256(entry["summary"].encode("utf-8")).hexdigest()
        device = entry.get("device_id")
        identity = f"sleep|{device or 'unknown'}|{day}|{start_time or ''}|{end_time or ''}"
        minutes = {key: sleep.get(field) for key, field in (("deep", "dp"), ("light", "lt"), ("rem", "dt"), ("awake", "wk"))}
        stages = _sleep_stage_timeline(sleep, summary, day)
        # Métricas avançadas de cama (`obt`/`ebt`, `is`, `lb`, `rhr`) e cochilos diurnos (`odd_stage`).
        wake_midnight = None
        try:
            offset_seconds = int(float(summary.get("tz")))
            if abs(offset_seconds) <= 18 * 60 * 60:
                wake_midnight = datetime.combine(date.fromisoformat(day[:10]), datetime.min.time(), tzinfo=timezone(timedelta(seconds=offset_seconds)))
        except (TypeError, ValueError):
            wake_midnight = None

        in_bed_time = out_of_bed_time = None
        time_in_bed_min = sleep_latency_min = lingering_after_wake_min = sleep_efficiency_pct = sleep_rhr_bpm = None
        obt, ebt = sleep.get("obt"), sleep.get("ebt")
        if (
            wake_midnight is not None
            and not isinstance(obt, bool)
            and not isinstance(ebt, bool)
            and isinstance(obt, (int, float))
            and isinstance(ebt, (int, float))
            and ebt > obt
            and 0 < (ebt - obt) <= 24 * 60
        ):
            in_bed_time = (wake_midnight + timedelta(minutes=int(round(obt)))).isoformat()
            out_of_bed_time = (wake_midnight + timedelta(minutes=int(round(ebt)))).isoformat()
            time_in_bed_min = int(round(ebt - obt))
            asleep_sum = sum(int(v) for k, v in minutes.items() if k in ("deep", "light", "rem") and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0)
            if asleep_sum > 0 and time_in_bed_min >= asleep_sum:
                sleep_efficiency_pct = round(asleep_sum / time_in_bed_min * 100.0, 1)

        onset_raw = sleep.get("is")
        if not isinstance(onset_raw, bool) and isinstance(onset_raw, (int, float)) and 0 <= onset_raw <= 360:
            sleep_latency_min = int(round(onset_raw))
        linger_raw = sleep.get("lb")
        if not isinstance(linger_raw, bool) and isinstance(linger_raw, (int, float)) and 0 <= linger_raw <= 360:
            lingering_after_wake_min = int(round(linger_raw))
        rhr_raw = sleep.get("rhr")
        if not isinstance(rhr_raw, bool) and isinstance(rhr_raw, (int, float)) and 20 <= rhr_raw <= 250:
            sleep_rhr_bpm = int(round(rhr_raw))

        naps: list[dict[str, Any]] = []
        nap_minutes = 0
        nap_count = 0
        odd_stage_parsed = False
        raw_odd = sleep.get("odd_stage")
        if isinstance(raw_odd, list) and raw_odd and all(isinstance(s, dict) for s in raw_odd):
            odd_stage_parsed = True
            valid_segs: list[tuple[int, int, int]] = []
            for seg in raw_odd:
                mode, n_start, n_stop = seg.get("mode"), seg.get("start"), seg.get("stop")
                if (
                    isinstance(mode, bool) or not isinstance(mode, (int, float))
                    or isinstance(n_start, bool) or not isinstance(n_start, (int, float))
                    or isinstance(n_stop, bool) or not isinstance(n_stop, (int, float))
                    or n_stop < n_start or (n_stop - n_start) > 24 * 60
                ):
                    continue
                valid_segs.append((int(n_start), int(n_stop), int(mode)))
            valid_segs.sort(key=lambda x: x[0])
            last_stop: int | None = None
            for n_start, n_stop, mode in valid_segs:
                stage_name = {4: "light", 5: "deep", 7: "awake", 8: "rem", 11: "rem"}.get(mode, "unknown")
                dur = n_stop - n_start + 1
                if mode != 7:
                    nap_minutes += dur
                    if last_stop is None or (n_start - last_stop) > 15:
                        nap_count += 1
                    last_stop = max(last_stop, n_stop) if last_stop is not None else n_stop
                nap_entry: dict[str, Any] = {
                    "stage": stage_name,
                    "duration_minutes": dur,
                    "raw_mode": mode if stage_name == "unknown" else None,
                }
                if wake_midnight is not None:
                    nap_entry["start_time"] = (wake_midnight + timedelta(minutes=n_start)).isoformat()
                    nap_entry["end_time"] = (wake_midnight + timedelta(minutes=n_stop + 1)).isoformat()
                naps.append(nap_entry)

        if (
            start_time is None
            and end_time is None
            and not stages
            and not naps
            and all((not isinstance(v, (int, float)) or v <= 0) for v in minutes.values())
        ):
            continue
        unparsed_keys = ("data_slp",) if odd_stage_parsed else ("odd_stage", "data_slp")
        normalized = {
            "schema_version": 2,
            "date_ref": day,
            "start_time": start_time,
            "end_time": end_time,
            "in_bed_time": in_bed_time,
            "out_of_bed_time": out_of_bed_time,
            "time_in_bed_min": time_in_bed_min,
            "sleep_latency_min": sleep_latency_min,
            "lingering_after_wake_min": lingering_after_wake_min,
            "sleep_efficiency_pct": sleep_efficiency_pct,
            "sleep_rhr_bpm": sleep_rhr_bpm,
            "sleep_score": sleep.get("ss"),
            "awakenings": sleep.get("wc"),
            "minutes": minutes,
            "stages": stages,
            "naps": naps,
            "nap_count": nap_count,
            "nap_minutes": nap_minutes,
            "unparsed_stage_fields": {key: sleep[key] for key in unparsed_keys if key in sleep},
            "snapshot_sha256": snapshot_hash,
        }
        events.append({"id": hashlib.sha256(identity.encode()).hexdigest(), "event_type": "sleep_episode",
                       "device_id": str(device) if device is not None else None, "start_time": start_time or day,
                       "end_time": end_time, "normalized_json": json.dumps(normalized, ensure_ascii=False, sort_keys=True),
                       "raw_hash": raw_hash, "parser_version": "2"})
    return events


def _workout_detail_events(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "workout_details.json"
    try:
        raw_snapshot = path.read_bytes()
        payload = json.loads(raw_snapshot.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    snapshot_hash = hashlib.sha256(raw_snapshot).hexdigest()
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return []
    summaries_by_track: dict[str, dict[str, Any]] = {}
    try:
        history = json.loads((data_dir / "workout_history.json").read_text(encoding="utf-8"))
        raw_summaries = history.get("data", {}).get("summary", []) if isinstance(history, dict) else []
        if isinstance(raw_summaries, list):
            for summary in raw_summaries:
                if isinstance(summary, dict) and summary.get("trackid") is not None:
                    duration = get_workout_duration_seconds(summary)
                    summaries_by_track[str(summary["trackid"])] = {
                        "dis": summary.get("dis"), "duration_seconds": duration, "type": summary.get("type"),
                    }
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, AttributeError, TypeError):
        pass
    events = []
    for item in items:
        if not isinstance(item, dict) or item.get("trackid") is None:
            continue
        track_id = str(item["trackid"])
        detail = item.get("detail")
        raw = json.dumps(detail, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        stamp = _timestamp_iso(track_id)
        sport_code = item.get("sport_code")
        if sport_code is None:
            sport_code = (summaries_by_track.get(track_id) or {}).get("type")
        if sport_code is None:
            sport_code = item.get("sport")
        decoded = decode_zepp_workout_detail(
            detail, summaries_by_track.get(track_id), sport_code, data_dir=data_dir
        ) if detail else None
        normalized = {"schema_version": 1, "trackid": track_id, "sport": item.get("sport"),
                      "sport_code": sport_code, "status": item.get("status"), "detail": detail,
                      "decoded": decoded, "snapshot_sha256": snapshot_hash}
        detail_data = detail.get("data") if isinstance(detail, dict) else None
        device = detail_data.get("deviceid") if isinstance(detail_data, dict) else None
        events.append({"id": hashlib.sha256(f"workout_detail|{track_id}".encode()).hexdigest(),
                       "event_type": "workout_detail", "device_id": str(device) if device is not None else None, "start_time": stamp,
                       "end_time": stamp, "normalized_json": json.dumps(normalized, ensure_ascii=False, sort_keys=True),
                       "raw_hash": hashlib.sha256(raw.encode("utf-8")).hexdigest(), "parser_version": "2"})
    return events


def _structured_payload_events(data_dir: Path, filename: str, event_type: str) -> list[dict[str, Any]]:
    path = data_dir / filename
    try:
        raw_snapshot = path.read_bytes()
        payload = json.loads(raw_snapshot.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    snapshot_hash = hashlib.sha256(raw_snapshot).hexdigest()
    items = payload.get("items", []) if isinstance(payload, dict) else []
    if not isinstance(items, list):
        return []
    events = []
    for item in items:
        if not isinstance(item, dict):
            continue
        raw = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        raw_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        stamp = item.get("timestamp") or item.get("generatedTime") or item.get("createTime") or item.get("date_time")
        start_time = _event_time(stamp)
        external_id = item.get("id") or item.get("eventId") or item.get("event_id") or stamp
        identity = f"{event_type}|{external_id}|{item.get('subType') or item.get('type') or ''}"
        normalized = json.dumps({"schema_version": 1, "item": item, "snapshot_sha256": snapshot_hash}, ensure_ascii=False, sort_keys=True)
        events.append({"id": hashlib.sha256(identity.encode("utf-8")).hexdigest(), "event_type": event_type,
                       "device_id": str(item.get("deviceId")) if item.get("deviceId") is not None else None,
                       "start_time": start_time, "end_time": start_time, "normalized_json": normalized,
                       "raw_hash": raw_hash, "parser_version": "1"})
    return events


def _has_importable_daily_value(record: dict[str, Any]) -> bool:
    """Accept a day only when a supported metric or non-empty series exists."""
    metadata = {"data_referencia", "status_dados", "hrv_method", "hrv_source", "rhr_method", "rhr_stream", "vo2_max_measured_at", "vo2_max_modality", "data_pesagem"}
    count_fields = {"amostras_hrv_rmssd", "amostras_spo2", "amostras_estresse", "amostras_temperatura",
                    "all_day_stress_samples", "treinos_zepp_qtd"}

    def contains_measurement(value: Any) -> bool:
        if isinstance(value, dict):
            return any(contains_measurement(child) for child in value.values())
        if isinstance(value, (list, tuple)):
            return any(contains_measurement(child) for child in value)
        if isinstance(value, bool):
            return False
        if isinstance(value, (int, float)):
            return True
        return False

    for key, value in record.items():
        if key in metadata or key.startswith("status_") or value is None:
            continue
        if key in count_fields:
            if isinstance(value, (int, float)) and value > 0:
                return True
            continue
        if contains_measurement(value):
            return True
    return False


def _make_result(
    records_read: int,
    records_inserted: int,
    records_rejected: int,
    source_path: Path,
    status: str,
    summary: str,
    exception_type: str | None = None,
    exception_message: str | None = None,
    workouts_inserted: int = 0,
) -> Dict[str, Any]:
    return {
        "records_read": records_read,
        "records_inserted": records_inserted,
        "records_rejected": records_rejected,
        "workouts_inserted": workouts_inserted,
        "source_path": str(source_path),
        "status": status,
        "summary": summary,
        "exception_type": exception_type,
        "exception_message": exception_message,
    }



def import_zepp_data(
    zepp_data_dir: str | Path,
    repo: LongevityRepository,
    days: int | None = None,
    full: bool = False,
    *,
    collect: bool = True,
    fill_missing_only: bool = False,
    start_date: date | None = None,
    end_date: date | None = None,
) -> Dict[str, Any]:
    """Aciona a coleta da nuvem Zepp e importa as métricas para o repositório.

    Retorna um dicionário ImportResult com diagnóstico completo.
    """
    today = date.today()
    if (start_date is None) != (end_date is None) or (start_date is not None and end_date is not None and end_date < start_date):
        raise ValueError("start_date e end_date devem ser informadas juntas e em ordem cronológica")
    if start_date is not None and end_date is not None:
        days = (end_date - start_date).days + 1
        reference_dates = [start_date + timedelta(days=offset) for offset in range(days)]
    elif days is None:
        if full:
            days = max(365, (today - date(2026, 1, 1)).days + 1)
        else:
            latest_metric_date = None
            if hasattr(repo, "get_latest_daily_metric_date"):
                try:
                    latest_metric_date = repo.get_latest_daily_metric_date(source="Zepp")
                except Exception:
                    latest_metric_date = None

            if latest_metric_date:
                try:
                    last_d = date.fromisoformat(latest_metric_date[:10])
                    delta = (today - last_d).days
                    days = max(2, delta + 2)
                except Exception:
                    days = 7
            else:
                days = max(365, (today - date(2026, 1, 1)).days + 1)
        reference_dates = [today - timedelta(days=offset) for offset in range(days)]
    else:
        reference_dates = [today - timedelta(days=offset) for offset in range(days)]

    data_dir = Path(zepp_data_dir)
    if not data_dir.exists():
        result = _make_result(
            records_read=0,
            records_inserted=0,
            records_rejected=0,
            source_path=data_dir,
            status="ERRO",
            summary="O diretório de dados do Zepp não existe.",
            exception_type="MISSING_CONFIGURATION",
        )
        repo.log_pipeline_run("Zepp", 0, result["status"], result["summary"])
        return result

    metadata_path = data_dir / "metadata.json"
    if collect and metadata_path.is_file():
        try:
            meta = json.loads(metadata_path.read_text(encoding="utf-8"))
            s_val = str(meta.get("status", "")).upper()
            e_val = str(meta.get("error", "")).upper()
            auth_keywords = ("AUTH_ERROR", "TOKEN_EXPIRED", "UNAUTHORIZED", "TOKEN EXPIRED", "FORBIDDEN")
            if (
                any(kw in s_val for kw in auth_keywords)
                or any(kw in e_val for kw in auth_keywords)
                or meta.get("error_code") in (401, 403)
                or meta.get("status_code") in (401, 403)
                or bool(meta.get("auth_error"))
            ):
                auth_msg = (
                    "Token Zepp expirado ou não autorizado (401/403). "
                    "Por favor, renove o token nas instruções de configuração do Zepp."
                )
                result = _make_result(
                    records_read=0,
                    records_inserted=0,
                    records_rejected=0,
                    source_path=data_dir,
                    status="ERRO",
                    summary=auth_msg,
                    exception_type="ZeppAuthError",
                    exception_message=auth_msg,
                )
                repo.log_pipeline_run("Zepp", 0, result["status"], result["summary"])
                return result
        except (OSError, ValueError, json.JSONDecodeError):
            pass


    zepp_scripts_dir = data_dir.parent / "scripts"
    if collect and zepp_scripts_dir.exists():
        try:
            try:
                run_zepp_cloud_fetch(zepp_scripts_dir, days=days, full=full)
            except TypeError:
                run_zepp_cloud_fetch(zepp_scripts_dir)
        except ZeppCloudFetchError as exc:
            message = str(exc).lower()
            _mark_stream_fetch_failure(repo, "auth_error" if "401/403" in message or "não autorizado" in message else "fetch_error")
            result = _make_result(
                records_read=0,
                records_inserted=0,
                records_rejected=0,
                source_path=data_dir,
                status="ERRO",
                summary=(
                    "A coleta Zepp não foi concluída; os snapshots anteriores não foram importados. "
                    f"Motivo: {exc}"
                ),
                exception_type=type(exc).__name__,
                exception_message=str(exc),
            )
            repo.log_pipeline_run("Zepp", 0, result["status"], result["summary"])
            return result

    try:
        if not zepp_scripts_dir.exists():
            sys.modules.pop("health_metrics", None)
            raise ImportError(f"Módulo health_metrics não encontrado em {zepp_scripts_dir}")
        if str(zepp_scripts_dir) not in sys.path:
            sys.path.insert(0, str(zepp_scripts_dir))
        hm_mod = sys.modules.get("health_metrics")
        if hm_mod is not None:
            hm_path = getattr(hm_mod, "__file__", None)
            if hm_path is None or Path(hm_path).parent.resolve() != zepp_scripts_dir.resolve():
                sys.modules.pop("health_metrics", None)
        from health_metrics import build_zepp_daily_record

        snapshot_references = _snapshot_references(data_dir)
        records_read = 0
        records_inserted = 0
        records_rejected = 0
        existing_by_date: dict[str, dict[str, Any]] = {}
        if fill_missing_only and reference_dates:
            existing_by_date = {
                row["date_ref"]: row
                for row in repo.get_daily_metrics_between(
                    min(reference_dates).isoformat(), max(reference_dates).isoformat()
                )
                if row.get("date_ref")
            }
        pending_daily: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
        pending_points: list[dict[str, Any]] = []
        imported_at = datetime.now(timezone.utc).isoformat()
        raw_metadata_by_device: dict[tuple[str, str | None, str | None], str] = {}

        def flush_import_batch() -> None:
            nonlocal records_inserted
            written, _ = repo.project_daily_import(pending_daily, pending_points, fill_missing_only=fill_missing_only)
            records_inserted += written
            pending_points.clear()
            pending_daily.clear()

        for ref in reference_dates:
            records_read += 1
            rec = build_zepp_daily_record(data_dir, ref)
            if rec:
                raw_hrv_series = rec.get("hrv_rmssd_series", [])
                selected_hrv = select_zepp_rmssd(raw_hrv_series)
                if raw_hrv_series:
                    rec = dict(rec)
                    rec["hrv_rmssd_series"] = selected_hrv
                    rec["hrv_rmssd_media_ms"] = (
                        sum(sample[1] for sample in selected_hrv) / len(selected_hrv) if selected_hrv else None
                    )
                    rec["hrv_method"] = (
                        "RMSSD_mean" if selected_hrv else "Zepp_sleep_summary" if rec.get("hrv_sono_ms") is not None else None
                    )
                    rec["hrv_source"] = (
                        "HRVRMSSD/real_data" if selected_hrv else "readiness/watch_score.sleepHRV" if rec.get("hrv_sono_ms") is not None else None
                    )
                    rec["amostras_hrv_rmssd"] = len(selected_hrv)
                rhr_val = rec.get("fc_repouso_bpm") if rec.get("fc_repouso_bpm") is not None else rec.get("rhr_sono_bpm")
                if _has_importable_daily_value(rec):
                    mapped = {
                        "date_ref": rec["data_referencia"],
                        "steps": rec.get("passos_zepp"),
                        "calories": rec.get("calorias_zepp"),
                        "sleep_minutes": rec.get("sono_zepp_min"),
                        "sleep_deep_min": rec.get("sono_profundo_min"),
                        "sleep_light_min": rec.get("sono_leve_min"),
                        "sleep_rem_min": rec.get("sono_rem_min"),
                        "sleep_awake_min": rec.get("tempo_acordado_min"),
                        "sleep_start": rec.get("sono_inicio"),
                        "sleep_end": rec.get("sono_fim"),
                        "rhr_bpm": rhr_val,
                        "avg_hr_bpm": rec.get("fc_media_bpm"),
                        "hrv_ms": rec.get("hrv_rmssd_media_ms") if rec.get("hrv_rmssd_media_ms") is not None else rec.get("hrv_sono_ms"),
                        "hrv_method": rec.get("hrv_method"),
                        "hrv_source": rec.get("hrv_source"),
                        "readiness_score": rec.get("readiness"),
                        "vo2_max": rec.get("vo2_max"),
                        "vo2_max_measured_at": rec.get("vo2_max_measured_at"),
                        "vo2_max_modality": rec.get("vo2_max_modality"),
                        "vo2_max_run": rec.get("vo2_max_run"),
                        "vo2_max_walking": rec.get("vo2_max_walking"),
                        "skin_temp_delta_c": rec.get("skin_temp_delta_c", rec.get("temperatura_c")),
                        "sleep_score": rec.get("sleep_score"),
                        "sleep_awakenings": rec.get("sleep_awakenings"),
                        "sleep_time_in_bed_min": rec.get("tempo_na_cama_min"),
                        "sleep_latency_min": rec.get("latencia_sono_min"),
                        "sleep_lingering_min": rec.get("permanencia_pos_acordar_min"),
                        "sleep_efficiency_pct": rec.get("eficiencia_sono_pct"),
                        "nap_minutes": rec.get("cochilos_min"),
                        "nap_count": rec.get("cochilos_qtd"),
                        "daily_distance_m": rec.get("distancia_diaria_m"),
                        "hourly_steps_json": json.dumps(rec.get("passos_horarios"), ensure_ascii=False, separators=(",", ":"))
                            if isinstance(rec.get("passos_horarios"), dict) else None,
                        "body_battery_start": rec.get("body_battery_inicial"),
                        "body_battery_end": rec.get("body_battery_final"),
                        "pai_daily": rec.get("pai_diario"),
                        "pai_total": rec.get("pai_total"),
                        "pai_zones_json": json.dumps(rec.get("pai_zonas"), ensure_ascii=False) if rec.get("pai_zonas") else None,
                        "stress_samples": rec.get("amostras_estresse"),
                        "spo2_avg_pct": rec.get("spo2_media_pct"),
                        "spo2_min_pct": rec.get("spo2_min_pct"),
                        "spo2_max_pct": rec.get("spo2_max_pct"),
                        "spo2_measurement_count": rec.get("spo2_measurement_count", rec.get("amostras_spo2")),
                        "spo2_odi_index": rec.get("spo2_odi_index"),
                        "spo2_osa_decrease_pct": rec.get("spo2_osa_decrease_pct"),
                        "respiratory_rate_rpm": rec.get("frequencia_respiratoria_rpm"),
                        "all_day_stress_samples": rec.get("all_day_stress_samples"),
                        "all_day_stress_summary_json": json.dumps(rec.get("all_day_stress_summary"), ensure_ascii=False)
                            if rec.get("all_day_stress_summary") else None,
                        "readiness_components_json": json.dumps(rec.get("readiness_components"), ensure_ascii=False)
                            if rec.get("readiness_components") else None,
                        "systolic_bp": rec.get("pressao_sistolica_mmhg"),
                        "diastolic_bp": rec.get("pressao_diastolica_mmhg"),
                        "pai_score": rec.get("pai"),
                        "training_load_daily": rec.get("carga_diaria"),
                        "training_load_rolling": rec.get("carga_acumulada"),
                        "training_load_optimal_min": rec.get("faixa_carga_min"),
                        "training_load_optimal_max": rec.get("faixa_carga_max"),
                        "workout_count": rec.get("treinos_zepp_qtd", 0),
                        "workout_duration_min": rec.get("duracao_treinos_min"),
                        "source": "Zepp",
                    }
                    if rec.get("peso_kg") is not None:
                        mapped["weight_kg"] = rec.get("peso_kg")
                    if rec.get("imc") is not None:
                        mapped["bmi"] = rec.get("imc")

                    existing_daily = existing_by_date.get(rec["data_referencia"]) if fill_missing_only else None
                    if existing_daily:
                        for field in mapped:
                            if field not in {"date_ref", "source", "hrv_method", "hrv_source"} and existing_daily.get(field) is not None:
                                mapped[field] = None
                        # `source` is a row-level legacy label. A mixed day
                        # must keep its existing label; per-metric provenance
                        # is recorded in daily_metric_quality.
                        mapped["source"] = None
                        if existing_daily.get("hrv_ms") is not None:
                            mapped["hrv_method"] = None
                            mapped["hrv_source"] = None
                    points = []
                    point_streams = (
                        ("hrv_rmssd", "ms", raw_hrv_series),
                        ("heart_rate_band", "bpm", rec.get("heart_rate_band_series", [])),
                        ("heart_rate_event", "bpm", rec.get("heart_rate_event_series", [])),
                        ("respiratory_rate", "brpm", rec.get("respiratory_rate_series", [])),
                        ("body_battery", "index", rec.get("body_battery_series", [])),
                        ("all_day_stress", "score", rec.get("all_day_stress_series", [])),
                    )
                    # Backward-compatible fallback for test fixtures or a parser
                    # version that only emits the former merged heart-rate series.
                    if not point_streams[1][2] and not point_streams[2][2] and rec.get("heart_rate_series"):
                        point_streams = (
                            point_streams[0],
                            ("heart_rate_band", "bpm", rec.get("heart_rate_series", [])),
                            point_streams[2],
                            point_streams[3],
                            point_streams[4],
                            point_streams[5],
                        )
                    for stream, unit, samples in point_streams:
                        for sample in samples if isinstance(samples, list) else []:
                            if not isinstance(sample, (tuple, list)) or len(sample) not in (2, 3):
                                continue
                            timestamp, value = sample[0], sample[1]
                            device_id = sample[2] if len(sample) == 3 else None
                            fields = value if isinstance(value, dict) else {"value": value}
                            for component, numeric in fields.items():
                                try:
                                    numeric = float(numeric)
                                except (TypeError, ValueError):
                                    continue
                                stamp = str(timestamp)
                                key = f"{stream}|{component}|{device_id or 'unknown'}|{stamp}"
                                point_id = hashlib.sha256(key.encode("utf-8")).hexdigest()
                                device_key = str(device_id) if device_id is not None else None
                                snapshot_reference = snapshot_references.get(_SERIES_SNAPSHOT_STREAM.get(stream, ""))
                                metadata_key = (rec["data_referencia"], device_key, snapshot_reference)
                                raw_json = raw_metadata_by_device.get(metadata_key)
                                if raw_json is None:
                                    raw_json = json.dumps({
                                        "date_ref": rec["data_referencia"], "device_id": device_id,
                                        "snapshot_reference": snapshot_reference,
                                        "parser_version": ZEPP_DAILY_PARSER_VERSION,
                                    }, separators=(",", ":"))
                                    raw_metadata_by_device[metadata_key] = raw_json
                                points.append({
                                    "id": point_id, "provider": "zepp", "data_type": f"{stream}.{component}",
                                    "source": f"Zepp:{device_id}" if device_id else "Zepp", "start_time": stamp, "end_time": stamp,
                                    "recorded_at": imported_at, "value": numeric,
                                    "unit": unit, "raw_json": raw_json,
                                })
                    if points:
                        pending_points.extend(points)

                    # Persiste a cobertura e qualidade dos dados para o dia via METRICS_CATALOG
                    quality_items = []
                    hrv_daily_value = rec.get("hrv_rmssd_media_ms")
                    if hrv_daily_value is None:
                        hrv_daily_value = rec.get("hrv_sono_ms")
                    expected_keys = [
                        ("hrv_ms", hrv_daily_value),
                        ("rhr_bpm", rhr_val),
                        ("avg_hr_bpm", rec.get("fc_media_bpm")),
                        ("steps", rec.get("passos_zepp")),
                        ("calories", rec.get("calorias_zepp")),
                        ("sleep_minutes", rec.get("sono_zepp_min")),
                        ("sleep_deep_min", rec.get("sono_profundo_min")),
                        ("sleep_light_min", rec.get("sono_leve_min")),
                        ("sleep_rem_min", rec.get("sono_rem_min")),
                        ("sleep_awake_min", rec.get("tempo_acordado_min")),
                        ("sleep_time_in_bed_min", rec.get("tempo_na_cama_min")),
                        ("sleep_latency_min", rec.get("latencia_sono_min")),
                        ("sleep_efficiency_pct", rec.get("eficiencia_sono_pct")),
                        ("nap_minutes", rec.get("cochilos_min")),
                        ("daily_distance_m", rec.get("distancia_diaria_m")),
                        ("spo2_avg_pct", rec.get("spo2_media_pct")),
                        ("spo2_max_pct", rec.get("spo2_max_pct")),
                        ("spo2_min_pct", rec.get("spo2_min_pct")),
                        ("spo2_odi_index", rec.get("spo2_odi_index")),
                        ("spo2_osa_decrease_pct", rec.get("spo2_osa_decrease_pct")),
                        ("spo2_measurement_count", rec.get("spo2_measurement_count", rec.get("amostras_spo2"))),
                        ("respiratory_rate_rpm", rec.get("frequencia_respiratoria_rpm")),
                        ("pai_score", rec.get("pai")),
                        ("pai_daily", rec.get("pai_diario")),
                        ("pai_total", rec.get("pai_total")),
                        ("training_load_daily", rec.get("carga_diaria")),
                        ("training_load_rolling", rec.get("carga_acumulada")),
                        ("training_load_optimal_min", rec.get("faixa_carga_min")),
                        ("training_load_optimal_max", rec.get("faixa_carga_max")),
                        ("workout_count", rec.get("treinos_zepp_qtd")),
                        ("workout_duration_min", rec.get("duracao_treinos_min")),
                        ("readiness_score", rec.get("readiness")),
                        ("vo2_max", rec.get("vo2_max")),
                        ("sleep_score", rec.get("sleep_score")),
                        ("body_battery_start", rec.get("body_battery_inicial")),
                        ("body_battery_end", rec.get("body_battery_final")),
                        ("skin_temp_delta_c", rec.get("skin_temp_delta_c")),
                        ("weight_kg", rec.get("peso_kg")),
                        ("bmi", rec.get("imc")),
                        ("systolic_bp", rec.get("pressao_sistolica_mmhg")),
                        ("diastolic_bp", rec.get("pressao_diastolica_mmhg")),
                        ("stress_samples", rec.get("amostras_estresse")),
                        ("all_day_stress_samples", rec.get("all_day_stress_samples")),
                    ]
                    metric_sample_counts = {
                        "hrv_ms": rec.get("amostras_hrv_rmssd") if rec.get("hrv_method") == "RMSSD_mean" else None,
                        "spo2_avg_pct": rec.get("amostras_spo2"),
                        "spo2_min_pct": rec.get("amostras_spo2"),
                        "spo2_max_pct": rec.get("amostras_spo2"),
                        "avg_hr_bpm": len(rec.get("heart_rate_band_series") or rec.get("heart_rate_event_series") or []),
                        "respiratory_rate_rpm": len(rec.get("respiratory_rate_series") or []),
                        "body_battery_start": len(rec.get("body_battery_series") or []),
                        "body_battery_end": len(rec.get("body_battery_series") or []),
                        "all_day_stress_samples": rec.get("all_day_stress_samples", 0),
                        "stress_samples": rec.get("amostras_estresse", 0),
                    }
                    hrv_sample_times = [
                        stamp for sample in rec.get("hrv_rmssd_series") or []
                        if isinstance(sample, (tuple, list)) and sample
                        if (stamp := measurement_time(sample[0])) is not None
                    ]
                    for mkey, mval in expected_keys:
                        # An absent Zepp value must not replace the quality/provenance
                        # row for a measurement supplied by Google Health or manually.
                        if mval is None:
                            continue
                        if existing_daily and existing_daily.get(mkey) is not None:
                            continue
                        has_val = True
                        mdef = METRICS_CATALOG.get(mkey)
                        warnings = []
                        status = "unavailable"
                        coverage = 0.0

                        if has_val:
                            coverage = None  # Cobertura intraday não é verificável a partir de snapshot agregado diário
                            val_float = float(mval)
                            if mdef and mdef.plausible_min is not None and val_float < mdef.plausible_min:
                                status = "low"
                                warnings.append(f"Métrica {mkey} abaixo do mínimo plausível ({val_float} < {mdef.plausible_min})")
                            elif mdef and mdef.plausible_max is not None and val_float > mdef.plausible_max:
                                status = "low"
                                warnings.append(f"Métrica {mkey} acima do máximo plausível ({val_float} > {mdef.plausible_max})")
                            else:
                                status = "not_verifiable"
                        source_stream = _METRIC_SNAPSHOT_STREAM.get(mkey, "band_data")
                        if mkey == "hrv_ms" and rec.get("hrv_method") != "RMSSD_mean":
                            source_stream = "readiness"
                        if mkey == "hrv_ms":
                            method = rec.get("hrv_method")
                        elif mkey == "rhr_bpm" and rec.get("rhr_method"):
                            method = rec["rhr_method"]
                            source_stream = rec["rhr_stream"]
                        elif mkey == "vo2_max" and rec.get("vo2_max_modality") in ("run", "walking"):
                            method = f"zepp_vo2_{rec['vo2_max_modality']}"
                        else:
                            method = _METRIC_METHOD.get(mkey, "zepp_daily_summary")
                        quality_items.append({
                            "date_ref": rec["data_referencia"],
                            "metric_key": mkey,
                            "source": "Zepp",
                            "method": method,
                            "device_id": _metric_device_id(rec, mkey),
                            "original_reference": snapshot_references.get(source_stream),
                            "parser_version": ZEPP_DAILY_PARSER_VERSION,
                            "observed_at": imported_at,
                            "measured_at": (
                                rec.get("vo2_max_measured_at") if mkey == "vo2_max"
                                else rec.get("sono_fim") if mkey.startswith("sleep_")
                                else max(hrv_sample_times, default=None) if mkey == "hrv_ms" and rec.get("hrv_method") == "RMSSD_mean"
                                else None
                            ),
                            "sample_count": metric_sample_counts.get(mkey) or None,
                            "coverage_pct": coverage,
                            "quality_status": status,
                            "warnings": warnings,
                        })
                    daily_count_fields = {"workout_count", "stress_samples", "spo2_measurement_count", "all_day_stress_samples"}
                    has_daily_metric_value = any(value is not None for key, value in mapped.items()
                                                 if key not in {"date_ref", "source"} | daily_count_fields)
                    if has_daily_metric_value:
                        pending_daily.append((mapped, quality_items))
                else:
                    records_rejected += 1
            else:
                records_rejected += 1

            if len(pending_points) >= 10_000 or len(pending_daily) >= 50:
                flush_import_batch()

        flush_import_batch()

        # Ingestão e persistência de treinos individuais
        since_date = None
        has_existing_workouts = False
        if hasattr(repo, "count_workouts"):
            try:
                has_existing_workouts = repo.count_workouts() > 0
            except Exception:
                has_existing_workouts = False

        if not full and has_existing_workouts and days is not None:
            since_date = (today - timedelta(days=days + 1)).isoformat()

        parsed_workouts = parse_zepp_workouts(data_dir, since_date=since_date)
        workouts_inserted = repo.upsert_workouts(parsed_workouts)
        structured_events = (_food_events(data_dir) + _sleep_events(data_dir) + _workout_detail_events(data_dir)
                             + _structured_payload_events(data_dir, "spo2_odi.json", "spo2_odi")
                             + _structured_payload_events(data_dir, "spo2_osa.json", "spo2_osa")
                             + _structured_payload_events(data_dir, "lactate_threshold.json", "lactate_threshold")
                             + _structured_payload_events(data_dir, "charge_insight.json", "charge_insight"))
        repo.upsert_zepp_events(structured_events)
        metadata: dict[str, Any] = {}
        try:
            metadata = json.loads((data_dir / "metadata.json").read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            pass
        snapshot_manifest: dict[str, Any] = {}
        manifest_name = metadata.get("manifest") if isinstance(metadata, dict) else None
        if isinstance(manifest_name, str):
            try:
                snapshot_manifest = json.loads((data_dir / manifest_name).read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                pass
        collected_range = snapshot_manifest.get("date_range") if isinstance(snapshot_manifest, dict) else {}
        if not isinstance(collected_range, dict):
            collected_range = {}
        manifest_files = snapshot_manifest.get("files", []) if isinstance(snapshot_manifest, dict) else []
        manifest_by_filename = {item.get("filename"): item for item in manifest_files if isinstance(item, dict)} if isinstance(manifest_files, list) else {}
        for stream in ZEPP_STREAMS:
            snapshot = data_dir / f"{stream}.json"
            snapshot_payload: dict[str, Any] = {}
            if snapshot.is_file():
                try:
                    snapshot_payload = json.loads(snapshot.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                    pass
            entries = snapshot_payload.get("items") or snapshot_payload.get("events") or snapshot_payload.get("results") or snapshot_payload.get("data") or []
            if isinstance(entries, dict):
                entries = entries.get("summary", [])
            stats = metadata.get("stream_stats", {}).get(stream, {}) if isinstance(metadata.get("stream_stats"), dict) else {}
            stream_manifest = manifest_by_filename.get(f"{stream}.json", {})
            collector_status = stats.get("status")
            failed = (collector_status in {"error", "partial"} or bool(snapshot_payload.get("error"))
                      or snapshot_payload.get("collection_complete") is False)
            if collector_status == "disabled":
                stream_status = "disabled"
            elif collector_status == "unavailable":
                stream_status = "unavailable"
            elif collector_status == "error":
                stream_status = "error"
            elif collector_status == "no_data":
                stream_status = "no_data"
            elif not snapshot.is_file():
                stream_status = "unavailable"
            elif failed:
                stream_status = "partial"
            else:
                stream_status = "available"
            accepted_entries = sum(1 for entry in entries if isinstance(entry, dict)) if isinstance(entries, list) else 0
            repo.upsert_zepp_sync_state({
                "stream": stream,
                "window_start": None if collector_status == "disabled" else (stream_manifest.get("date_start") or collected_range.get("start")),
                "window_end": None if collector_status == "disabled" else (stream_manifest.get("date_end") or collected_range.get("end")),
                "status": stream_status,
                "fetched_at": metadata.get("fetched_at"),
                "last_success_at": metadata.get("fetched_at") if stream_status in {"available", "no_data"} else None,
                "parser_version": "1",
                "received_count": int(stats.get("received_count", len(entries) if isinstance(entries, list) else 0) or 0),
                "accepted_count": int(stats.get("accepted_count", accepted_entries) or 0),
                "rejected_count": int(stats.get("rejected_count", 0) or 0),
                "duplicate_count": int(stats.get("duplicate_count", snapshot_payload.get("duplicates_removed", 0)) or 0),
                "error_code": stats.get("error_code") or ("collection_incomplete" if failed else None),
            })

        result = _make_result(
            records_read=records_read,
            records_inserted=records_inserted,
            records_rejected=records_rejected,
            source_path=data_dir,
            status="SUCESSO",
            summary=f"Importados/Atualizados {records_inserted} registros do Zepp ({records_rejected} rejeitados de {records_read}). Treinos persistidos: {workouts_inserted}.",
            workouts_inserted=workouts_inserted,
        )
        repo.log_pipeline_run(
            "Zepp", records_inserted, result["status"], result["summary"]
        )
        if not fill_missing_only:
            try:
                repo.sync_latest_profile_weight()
            except Exception:
                pass
        return result


    except ImportError as exc:
        result = _make_result(
            records_read=0,
            records_inserted=0,
            records_rejected=0,
            source_path=data_dir,
            status="ERRO",
            summary=f"Módulo health_metrics não encontrado em {zepp_scripts_dir}",
            exception_type="ImportError",
            exception_message=str(exc),
        )
        repo.log_pipeline_run("Zepp", 0, result["status"], result["summary"])
        return result

    except Exception as exc:
        result = _make_result(
            records_read=0,
            records_inserted=0,
            records_rejected=0,
            source_path=data_dir,
            status="ERRO",
            summary=f"Falha ao processar Zepp: {exc}",
            exception_type=type(exc).__name__,
            exception_message=str(exc),
        )
        repo.log_pipeline_run("Zepp", 0, result["status"], result["summary"])
        return result
