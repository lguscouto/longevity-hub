#!/usr/bin/env python3
"""
Hermes ↔ Amazfit/Zepp Integration — Data Fetcher

Fetches all health data from Zepp API using zepp_health.py and saves
structured JSON to the data directory. Runs as a standalone script or
via Hermes cron job.

Usage:
    python fetch_zepp_data.py              # fetch last 14 days
    python fetch_zepp_data.py --days 30    # fetch last 30 days
    python fetch_zepp_data.py --summary    # print summary to stdout
    python fetch_zepp_data.py --all        # fetch ALL available data types
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# Force UTF-8 encoding for stdout/stderr on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Paths ──────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent  # ~/hermes-amazfit
ZEPP_CLI_DIR = BASE_DIR / "zepp-health-cli"
ZEPP_CLI = ZEPP_CLI_DIR / "zepp_health.py"
DATA_DIR = BASE_DIR / "data"
OPTIONAL_COLLECTOR_STREAMS = frozenset({
    "spo2_all", "workout_details", "food", "lactate_threshold", "charge_insight",
})

# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

try:
    from .storage_utils import (
        atomic_write_json,
        is_valid_payload,
        merge_health_payload,
        safe_load_json,
    )
except ImportError:  # pragma: no cover - supports direct script execution
    from storage_utils import (
        atomic_write_json,
        is_valid_payload,
        merge_health_payload,
        safe_load_json,
    )

try:
    from .zepp_quality import diff_manifests, validate_payloads
except ImportError:  # pragma: no cover - supports direct script execution
    from zepp_quality import diff_manifests, validate_payloads


_ZEPP_ENV_BY_KEY = {
    "app_token": "ZEPP_APP_TOKEN",
    "user_id": "ZEPP_USER_ID",
    "host": "ZEPP_HOST",
    "app_platform": "ZEPP_APP_PLATFORM",
    "lang": "ZEPP_LANG",
    "country": "ZEPP_COUNTRY",
    "timezone": "ZEPP_TIMEZONE",
}


def _load_dotenv_fallback() -> None:
    try:
        from longevidade.env import load_project_dotenv
        load_project_dotenv()
        return
    except ImportError:
        pass
    env_py = BASE_DIR.parent.parent / "src" / "longevidade" / "env.py"
    if env_py.is_file():
        import importlib.util
        spec = importlib.util.spec_from_file_location("longevidade_env_fallback", env_py)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.load_project_dotenv()


_load_dotenv_fallback()


def load_config() -> dict:
    """Load config from keyring/config.json with env vars (.env) overriding keys."""
    _load_dotenv_fallback()
    cfg: dict = {}
    import keyring
    stored = keyring.get_password("longevidade.integrations", "zepp_config")
    if stored is not None:
        cfg = json.loads(stored)
    else:
        config_paths = [
            ZEPP_CLI_DIR / "config.json",
            Path.home() / ".config" / "zepp" / "config.json",
        ]
        for p in config_paths:
            if p.is_file():
                cfg = json.loads(p.read_text())
                break

    for key, env_name in _ZEPP_ENV_BY_KEY.items():
        value = os.environ.get(env_name, "").strip()
        if value:
            cfg[key] = value

    if cfg.get("app_token") and cfg.get("user_id") and not str(cfg.get("host") or "").strip():
        cfg["host"] = "api-mifit-us3.zepp.com"

    return cfg


def check_config() -> bool:
    """Return True if config is properly set up."""
    cfg = load_config()
    return bool(cfg.get("app_token") and cfg.get("user_id"))


class ZeppAuthenticationError(RuntimeError):
    """Authentication failure that must stop the full collection run."""


def run_zepp_cmd(subcommand: str, *args: str) -> dict:
    """Run a zepp_health.py subcommand and return parsed JSON."""
    import subprocess

    cmd = [
        sys.executable,
        str(ZEPP_CLI),
        "--config",
        str(ZEPP_CLI_DIR / "config.json"),
        subcommand,
        "--json",
    ] + list(args)

    result = subprocess.run(cmd, capture_output=True, text=False, timeout=120, cwd=str(ZEPP_CLI_DIR))

    if result.returncode != 0:
        raw_text = result.stdout.decode("utf-8", errors="replace")
        try:
            error_payload = json.loads(raw_text)
        except json.JSONDecodeError:
            error_payload = {}
        if isinstance(error_payload, dict) and (error_payload.get("auth_error") or error_payload.get("error_code") in (401, 403)):
            raise ZeppAuthenticationError("Autenticação Zepp rejeitada; coleta interrompida e snapshots existentes preservados.")
        err_msg = "request_failed"
        print(f"[WARN] {subcommand} failed ({err_msg})", file=sys.stderr)
        return {"error": err_msg, "error_code": error_payload.get("error_code"), "returncode": result.returncode}

    try:
        raw_text = result.stdout.decode("utf-8", errors="replace")
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return {"error": "Invalid JSON response", "raw": result.stdout.decode("utf-8", errors="replace")[:500]}


def save_json(data: dict, filename: str) -> tuple[bool, str | None]:
    """Salva dados em DATA_DIR/filename atomicamente; NUNCA sobrescreve arquivos válidos em caso de erro."""
    path = DATA_DIR / filename
    if not is_valid_payload(data):
        err = data.get("error") if isinstance(data, dict) else "Payload inválido"
        return False, str(err)

    existing = safe_load_json(path)
    if isinstance(existing, dict):
        merged = merge_health_payload(existing, data)
    else:
        merged = data

    atomic_write_json(path, merged)
    return True, None


def _payload_records(data_type: str, payload: dict) -> list[dict]:
    """Return the records represented by a Zepp response for counting/audit."""
    if data_type == "workout_history":
        data = payload.get("data")
        records = data.get("summary") if isinstance(data, dict) else None
    elif data_type == "band_data":
        records = payload.get("data")
    else:
        records = payload.get("items") or payload.get("events") or payload.get("results")
        if not isinstance(records, list):
            records = payload.get("data")
            if isinstance(records, dict):
                records = records.get("items") or records.get("events") or records.get("results")
    return [record for record in records if isinstance(record, dict)] if isinstance(records, list) else []


def _payload_raw_records(data_type: str, payload: dict) -> list | None:
    """Return the endpoint's raw record list so invalid envelopes are countable."""
    if data_type == "workout_history":
        data = payload.get("data")
        return data.get("summary") if isinstance(data, dict) and isinstance(data.get("summary"), list) else None
    if data_type == "band_data":
        return payload.get("data") if isinstance(payload.get("data"), list) else None
    records = payload.get("items") or payload.get("events") or payload.get("results")
    if isinstance(records, list):
        return records
    data = payload.get("data")
    if isinstance(data, dict):
        for key in ("items", "events", "results"):
            if isinstance(data.get(key), list):
                return data[key]
    return None


def _record_date(record: dict) -> date | None:
    for key in ("date_time", "date", "dayId"):
        value = record.get(key)
        if isinstance(value, str):
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                pass

    candidates = [record.get(key) for key in ("timestamp", "trackid", "generatedTime", "createTime")]
    value = record.get("value")
    if isinstance(value, dict):
        candidates.insert(0, value.get("timestamp"))
    for candidate in candidates:
        try:
            timestamp = float(candidate)
        except (TypeError, ValueError):
            continue
        if timestamp > 10_000_000_000:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp, timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            continue
    return None


def _payload_record_count(data_type: str, payload: dict) -> int:
    return len(_payload_records(data_type, payload))


def _stream_stats_entry(data_type: str, payload: dict) -> dict[str, Any]:
    raw_records = _payload_raw_records(data_type, payload)
    accepted = len(_payload_records(data_type, payload))
    rejected = max(0, (len(raw_records) if raw_records is not None else 0) - accepted)
    duplicates = max(0, int(payload.get("duplicates_removed", 0) or 0))
    if payload.get("unavailable"):
        status = "unavailable"
    elif payload.get("error"):
        status = "error"
    elif payload.get("collection_complete") is False:
        status = "partial"
    else:
        status = "available" if accepted else "no_data"
    error_code = None
    if payload.get("error") or payload.get("unavailable"):
        error_code = str(payload.get("error_code") or ("endpoint_unavailable" if payload.get("unavailable") else "fetch_error"))
    return {
        "status": status,
        "received_count": accepted + rejected + duplicates,
        "accepted_count": accepted,
        "rejected_count": rejected,
        "duplicate_count": duplicates,
        "error_code": error_code,
    }


def _payload_nested_sample_count(data_type: str, payload: dict) -> int:
    """Count preserved nested samples, especially HRV-RMSSD observations."""
    if data_type != "hrv":
        return 0
    total = 0
    for record in _payload_records(data_type, payload):
        value = record.get("value")
        samples = value.get("samples") if isinstance(value, dict) else None
        if isinstance(samples, list):
            total += sum(1 for sample in samples if isinstance(sample, dict))
    return total


def _collection_window(days: int) -> tuple[str, str, str]:
    timezone_name = os.environ.get("ZEPP_TIMEZONE", "America/Sao_Paulo")
    try:
        local_now = datetime.now(ZoneInfo(timezone_name))
    except Exception:
        timezone_name = "UTC"
        local_now = datetime.now(timezone.utc)
    start = (local_now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = local_now.replace(hour=23, minute=59, second=59, microsecond=0)
    return start.strftime("%Y-%m-%dT%H:%M:%S"), end.strftime("%Y-%m-%dT%H:%M:%S"), timezone_name


def _fetch_user_events_day_chunks(preset: str, start_iso: str, end_iso: str, timezone_name: str, limit: int = 999) -> dict:
    """Fetch date-scoped events in bounded windows, retrying saturated windows daily."""
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = datetime.fromisoformat(end_iso)
    if end_dt < start_dt:
        return {"error": "invalid_collection_window", "items": []}
    items_by_key: dict[str, dict] = {}
    complete = True
    duplicate_count = 0
    error_code: str | None = None
    endpoint_unavailable = False

    def fetch_range(lo: datetime, hi: datetime) -> None:
        nonlocal complete, duplicate_count, error_code, endpoint_unavailable
        response = run_zepp_cmd("user-events-day", "--preset", preset, "--start", lo.strftime("%Y-%m-%dT%H:%M:%S"),
                                "--end", hi.strftime("%Y-%m-%dT%H:%M:%S"), "--timezone", timezone_name, "--limit", str(limit))
        if response.get("error"):
            complete = False
            error_code = str(response.get("error_code") or "request_failed")
            endpoint_unavailable = error_code in {"400", "404"} and not items_by_key
            return
        records = _payload_records("user_events", response)
        if len(records) >= limit and lo.date() < hi.date():
            midpoint = datetime.combine(lo.date() + timedelta(days=max(1, (hi.date() - lo.date()).days // 2)), datetime.min.time(), tzinfo=lo.tzinfo)
            fetch_range(lo, min(hi, midpoint - timedelta(seconds=1)))
            fetch_range(max(lo, midpoint), hi)
            return
        if len(records) >= limit:
            complete = False
        for record in records:
            if not isinstance(record, dict):
                continue
            key = hashlib.sha256(json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if key in items_by_key:
                duplicate_count += 1
            items_by_key[key] = record

    cursor = start_dt
    while cursor <= end_dt and not endpoint_unavailable:
        chunk_end_date = min(cursor.date() + timedelta(days=2), end_dt.date())
        chunk_end = end_dt if chunk_end_date == end_dt.date() else datetime.combine(chunk_end_date, datetime.max.time(), tzinfo=cursor.tzinfo).replace(microsecond=0)
        fetch_range(cursor, chunk_end)
        cursor = datetime.combine(chunk_end_date + timedelta(days=1), datetime.min.time(), tzinfo=cursor.tzinfo)
    return {"items": list(items_by_key.values()), "collection_complete": complete, "requested_limit": limit,
            "duplicates_removed": duplicate_count, "unavailable": endpoint_unavailable,
            "error": "endpoint_unavailable" if endpoint_unavailable else ("request_failed" if error_code and not items_by_key else None),
            "error_code": error_code}


def _fetch_user_events_chunks(preset: str, start_iso: str, end_iso: str, timezone_name: str, limit: int = 2000) -> dict:
    start_dt, end_dt = datetime.fromisoformat(start_iso), datetime.fromisoformat(end_iso)
    if end_dt < start_dt:
        return {"error": "invalid_collection_window", "items": []}
    collected: dict[str, dict] = {}
    complete = True
    duplicate_count = 0
    error_code: str | None = None
    endpoint_unavailable = False

    def fetch_range(lo: datetime, hi: datetime) -> None:
        nonlocal complete, duplicate_count, error_code, endpoint_unavailable
        response = run_zepp_cmd("user-events", "--preset", preset, "--start", lo.strftime("%Y-%m-%dT%H:%M:%S"),
                                "--end", hi.strftime("%Y-%m-%dT%H:%M:%S"), "--timezone", timezone_name, "--limit", str(limit))
        if response.get("error"):
            complete = False
            error_code = str(response.get("error_code") or "request_failed")
            endpoint_unavailable = error_code in {"400", "404"} and not collected
            return
        items = _payload_records("user_events", response)
        if len(items) >= limit and lo.date() < hi.date():
            midpoint = datetime.combine(lo.date() + timedelta(days=max(1, (hi.date() - lo.date()).days // 2)), datetime.min.time(), tzinfo=lo.tzinfo)
            fetch_range(lo, min(hi, midpoint - timedelta(seconds=1)))
            fetch_range(max(lo, midpoint), hi)
            return
        if len(items) >= limit:
            complete = False
        for item in items:
            if isinstance(item, dict):
                key = hashlib.sha256(json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                if key in collected:
                    duplicate_count += 1
                collected[key] = item

    cursor = start_dt
    while cursor <= end_dt and not endpoint_unavailable:
        chunk_end_date = min(cursor.date() + timedelta(days=6), end_dt.date())
        chunk_end = end_dt if chunk_end_date == end_dt.date() else datetime.combine(chunk_end_date, datetime.max.time(), tzinfo=cursor.tzinfo).replace(microsecond=0)
        fetch_range(cursor, chunk_end)
        cursor = datetime.combine(chunk_end_date + timedelta(days=1), datetime.min.time(), tzinfo=cursor.tzinfo)
    return {"items": list(collected.values()), "collection_complete": complete, "requested_limit": limit,
            "duplicates_removed": duplicate_count, "unavailable": endpoint_unavailable,
            "error": "endpoint_unavailable" if endpoint_unavailable else ("request_failed" if error_code and not collected else None),
            "error_code": error_code}


def _fetch_v2_events_chunks(preset: str, start_iso: str, end_iso: str, timezone_name: str, limit: int = 200) -> dict:
    """Split capped advanced event routes into seven-day windows and retry by day."""
    start_dt, end_dt = datetime.fromisoformat(start_iso), datetime.fromisoformat(end_iso)
    if end_dt < start_dt:
        return {"error": "invalid_collection_window", "items": []}
    records_by_key: dict[str, dict] = {}
    complete = True
    duplicate_count = 0
    error_code: str | None = None
    endpoint_unavailable = False

    def fetch_range(lo: datetime, hi: datetime) -> None:
        nonlocal complete, duplicate_count, error_code, endpoint_unavailable
        response = run_zepp_cmd("events", "--preset", preset, "--start", lo.strftime("%Y-%m-%dT%H:%M:%S"),
                                "--end", hi.strftime("%Y-%m-%dT%H:%M:%S"), "--timezone", timezone_name,
                                "--limit", str(limit))
        if response.get("error"):
            complete = False
            error_code = str(response.get("error_code") or "request_failed")
            endpoint_unavailable = error_code in {"400", "404"} and not records_by_key
            return
        items = _payload_records("events", response)
        if len(items) >= limit and lo.date() < hi.date():
            midpoint = lo.date() + timedelta(days=max(1, (hi.date() - lo.date()).days // 2))
            split = datetime.combine(midpoint, datetime.min.time())
            fetch_range(lo, split - timedelta(seconds=1))
            fetch_range(split, hi)
            return
        if len(items) >= limit:
            complete = False
        for item in items:
            key = hashlib.sha256(json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if key in records_by_key:
                duplicate_count += 1
            records_by_key[key] = item

    cursor = start_dt
    while cursor <= end_dt and not endpoint_unavailable:
        chunk_end_date = min(cursor.date() + timedelta(days=6), end_dt.date())
        chunk_end = end_dt if chunk_end_date == end_dt.date() else datetime.combine(chunk_end_date, datetime.max.time()).replace(microsecond=0)
        fetch_range(cursor, chunk_end)
        cursor = datetime.combine(chunk_end_date + timedelta(days=1), datetime.min.time())
    return {"items": list(records_by_key.values()), "collection_complete": complete, "requested_limit": limit,
            "duplicates_removed": duplicate_count, "unavailable": endpoint_unavailable,
            "error": "endpoint_unavailable" if endpoint_unavailable else ("request_failed" if error_code and not records_by_key else None),
            "error_code": error_code}


def _fetch_bounded_route_chunks(route: str, start_iso: str, end_iso: str, timezone_name: str,
                               limit: int, chunk_days: int = 7) -> dict:
    """Bound heart-rate, weight and band-data requests by local date windows."""
    start_dt, end_dt = datetime.fromisoformat(start_iso), datetime.fromisoformat(end_iso)
    if end_dt < start_dt:
        return {"error": "invalid_collection_window", "items": []}
    collected: dict[str, dict] = {}
    complete = True
    duplicate_count = 0

    def fetch_range(lo: datetime, hi: datetime) -> None:
        nonlocal complete, duplicate_count
        if route == "band-data":
            response = run_zepp_cmd("band-data", "--query-type", "detail", "--from-date", lo.date().isoformat(), "--to-date", hi.date().isoformat())
            records = response.get("data") if isinstance(response.get("data"), list) else []
        else:
            response = run_zepp_cmd(route, "--start", lo.strftime("%Y-%m-%dT%H:%M:%S"), "--end", hi.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "--timezone", timezone_name, "--days", str(chunk_days))
            records = _payload_records(route.replace("-", "_"), response)
        if response.get("error"):
            complete = False
            return
        if len(records) >= limit and lo.date() < hi.date():
            midpoint = lo.date() + timedelta(days=max(1, (hi.date() - lo.date()).days // 2))
            split = datetime.combine(midpoint, datetime.min.time())
            fetch_range(lo, split - timedelta(seconds=1))
            fetch_range(split, hi)
            return
        if len(records) >= limit:
            complete = False
        for record in records:
            if not isinstance(record, dict):
                continue
            if route == "band-data":
                identity = record.get("date_time") or record.get("date") or record.get("dayId")
            else:
                identity = record.get("id") or record.get("timestamp") or record.get("generatedTime") or record.get("createTime")
                identity = f"{identity}|{record.get('type')}|{record.get('deviceId')}" if identity is not None else None
            key = str(identity) if identity is not None else hashlib.sha256(
                json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            if key in collected:
                duplicate_count += 1
            collected[key] = record

    cursor = start_dt
    while cursor <= end_dt:
        chunk_end_date = min(cursor.date() + timedelta(days=chunk_days - 1), end_dt.date())
        chunk_end = end_dt if chunk_end_date == end_dt.date() else datetime.combine(chunk_end_date, datetime.max.time()).replace(microsecond=0)
        fetch_range(cursor, chunk_end)
        cursor = datetime.combine(chunk_end_date + timedelta(days=1), datetime.min.time())
    records = list(collected.values())
    return ({"data": records, "collection_complete": complete, "requested_limit": limit, "duplicates_removed": duplicate_count} if route == "band-data"
            else {"items": records, "collection_complete": complete, "requested_limit": limit, "duplicates_removed": duplicate_count})


def _fetch_workout_history_chunks(start_track_id: int, stop_track_id: int, limit: int = 200) -> dict:
    """Split workout history by track ID when a response reaches its cap."""
    collected: dict[str, dict] = {}
    complete = True
    duplicate_count = 0

    def fetch_range(lo: int, hi: int) -> None:
        nonlocal complete, duplicate_count
        response = run_zepp_cmd("run-history", "--sport", "run", "--start-track-id", str(lo), "--stop-track-id", str(hi))
        if response.get("error"):
            complete = False
            return
        items = _payload_records("workout_history", response)
        if len(items) >= limit and hi - lo > 1:
            midpoint = lo + (hi - lo) // 2
            fetch_range(lo, midpoint)
            fetch_range(midpoint + 1, hi)
            return
        if len(items) >= limit:
            complete = False
        for item in items:
            track = item.get("trackid") or item.get("trackId")
            if track is None:
                continue
            if str(track) in collected:
                duplicate_count += 1
            collected[str(track)] = item

    if stop_track_id < start_track_id:
        return {"data": {"summary": []}, "collection_complete": False}
    fetch_range(start_track_id, stop_track_id)
    ordered = sorted(collected.values(), key=lambda item: int(float(item.get("trackid") or item.get("trackId") or 0)))
    return {"data": {"summary": ordered}, "collection_complete": complete, "requested_limit": limit,
            "duplicates_removed": duplicate_count}


def build_data_manifest(
    data_dir: str | Path,
    fetched_at: str,
    days: int,
    data_types: list[str],
) -> dict:
    """Build a privacy-safe integrity manifest for saved Zepp snapshots."""
    directory = Path(data_dir)
    files = []
    all_dates: list[date] = []
    total_nested_sample_count = 0
    for data_type in data_types:
        path = directory / f"{data_type}.json"
        if not path.is_file():
            continue
        raw = path.read_bytes()
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        records = _payload_records(data_type, payload)
        record_dates = []
        for record in records:
            record_date = _record_date(record)
            if record_date is not None:
                record_dates.append(record_date)
        all_dates.extend(record_dates)
        nested_sample_count = _payload_nested_sample_count(data_type, payload)
        total_nested_sample_count += nested_sample_count
        files.append(
            {
                "filename": path.name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "size_bytes": len(raw),
                "record_count": len(records),
                "nested_sample_count": nested_sample_count,
                "date_start": min(record_dates).isoformat() if record_dates else None,
                "date_end": max(record_dates).isoformat() if record_dates else None,
            }
        )

    return {
        "schema_version": 2,
        "fetched_at": fetched_at,
        "days": days,
        "data_types": list(data_types),
        "total_record_count": sum(entry["record_count"] for entry in files),
        "total_nested_sample_count": total_nested_sample_count,
        "date_range": {
            "start": min(all_dates).isoformat() if all_dates else None,
            "end": max(all_dates).isoformat() if all_dates else None,
        },
        "files": files,
    }


def _save_manifest(manifest: dict) -> Path:
    return atomic_write_json(DATA_DIR / "manifest.json", manifest)


def archive_snapshot_payloads(data_dir: str | Path, manifest: dict) -> int:
    """Keep each response payload by content hash for offline parser replay."""
    directory = Path(data_dir)
    archived = 0
    for entry in manifest.get("files", []):
        if not isinstance(entry, dict):
            continue
        filename, expected_hash = entry.get("filename"), entry.get("sha256")
        if not isinstance(filename, str) or not isinstance(expected_hash, str) or len(expected_hash) != 64:
            continue
        source = directory / filename
        try:
            raw = source.read_bytes()
        except OSError:
            continue
        if hashlib.sha256(raw).hexdigest() != expected_hash:
            continue
        target_dir = directory / "snapshots" / expected_hash[:2]
        target = target_dir / f"{expected_hash}.json"
        if target.is_file():
            continue
        target_dir.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.tmp")
        try:
            with temporary.open("wb") as output:
                output.write(raw)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, target)
            archived += 1
        finally:
            if temporary.exists():
                temporary.unlink()
    return archived


def _read_previous_manifest() -> dict:
    payload = safe_load_json(DATA_DIR / "manifest.json")
    return payload if isinstance(payload, dict) else {}


def calculate_incremental_days(
    metadata_path: Path | None = None,
    default_full: int = 365,
    overlap_days: int = 2,
) -> int:
    """Calcula os dias necessários para sync incremental baseado na última coleta com sucesso."""
    path = metadata_path or (DATA_DIR / "metadata.json")
    meta = safe_load_json(path)
    if not isinstance(meta, dict):
        return default_full

    last_str = meta.get("fetched_at")
    if not last_str:
        return default_full

    try:
        if last_str.endswith("Z"):
            last_str = last_str[:-1] + "+00:00"
        last_dt = datetime.fromisoformat(last_str)
        now_dt = datetime.now(timezone.utc)
        elapsed_days = max(0, (now_dt - last_dt).days)
        return min(default_full, max(1, elapsed_days + overlap_days))
    except Exception:
        return default_full


def get_latest_workout_track_id(data_dir: Path | str | None = None) -> int | None:
    """Retorna o trackid mais recente (em segundos) encontrado no workout_history.json existente."""
    dir_path = Path(data_dir) if data_dir else DATA_DIR
    history_file = dir_path / "workout_history.json"
    if not history_file.is_file():
        return None
    data = safe_load_json(history_file)
    if not isinstance(data, dict):
        return None
    summary = data.get("data", {}).get("summary") if isinstance(data.get("data"), dict) else None
    if not isinstance(summary, list):
        return None
    max_track_id: int | None = None
    for item in summary:
        if not isinstance(item, dict):
            continue
        raw_id = item.get("trackid") or item.get("trackId")
        if raw_id is not None:
            try:
                val = int(float(raw_id))
                ts = int(val / 1000) if val > 1e11 else val
                if ts > 0:
                    if max_track_id is None or ts > max_track_id:
                        max_track_id = ts
            except (TypeError, ValueError):
                continue
    return max_track_id


def resolve_enabled_optional_streams(streams: set[str] | list[str] | tuple[str, ...] | None = None) -> set[str]:
    """Resolve opt-in collector flows; new endpoints stay disabled by default."""
    raw_streams = streams
    if raw_streams is None:
        raw_streams = [value.strip() for value in os.environ.get("ZEPP_ENABLED_OPTIONAL_STREAMS", "").split(",") if value.strip()]
    enabled = {str(value).strip() for value in raw_streams if str(value).strip()}
    invalid = enabled - OPTIONAL_COLLECTOR_STREAMS
    if invalid:
        raise ValueError("Fluxo Zepp opcional desconhecido: " + ", ".join(sorted(invalid)))
    return enabled


def _prepare_workout_detail_queue(
    summary_items: list[dict], prior_details: Any,
) -> tuple[dict[str, dict], dict[str, dict]]:
    """Build normalized workout_detail state indexed by trackid and queue pending tracks."""
    detail_by_track = {
        str(item.get("trackid")): item
        for item in (prior_details.get("items", []) if isinstance(prior_details, dict) else [])
        if isinstance(item, dict) and item.get("trackid") is not None
    }
    summary_by_track: dict[str, dict] = {
        str(workout["trackid"]): workout
        for workout in (summary_items if isinstance(summary_items, list) else [])
        if isinstance(workout, dict) and workout.get("trackid") is not None
    }
    legacy_sport_to_code = {"walking": 6, "ride": 9, "cycling": 9, "swimming": 12, "strength": 52}
    pending: dict[str, dict] = {}
    for track, item in detail_by_track.items():
        if item.get("status") == "complete":
            continue
        cleaned = dict(item)
        history_row = summary_by_track.get(track) or {}
        if cleaned.get("sport_code") is None:
            raw_code = history_row.get("type")
            try:
                if raw_code is not None:
                    cleaned["sport_code"] = int(float(raw_code))
            except (TypeError, ValueError):
                pass
            if cleaned.get("sport_code") is None:
                legacy_sport = str(cleaned.get("sport") or "").strip().lower()
                if legacy_sport in legacy_sport_to_code:
                    cleaned["sport_code"] = legacy_sport_to_code[legacy_sport]
        # Qualquer modalidade deve consultar /v1/sport/run/detail.json; destrava itens travados em 404 legado.
        if cleaned.get("sport") and cleaned.get("sport") != "run" and cleaned.get("last_error") == "detail_fetch_failed":
            cleaned.pop("last_error", None)
        cleaned["sport"] = "run"
        if not cleaned.get("source") and history_row.get("source") is not None:
            cleaned["source"] = str(history_row.get("source") or "")
        detail_by_track[track] = cleaned
        pending[track] = cleaned

    for track, workout in summary_by_track.items():
        if track not in detail_by_track:
            try:
                workout_type = int(float(workout.get("type", 1)))
            except (TypeError, ValueError):
                workout_type = 1
            pending[track] = {
                "timestamp": track,
                "trackid": track,
                "sport": "run",
                "sport_code": workout_type,
                "source": str(workout.get("source") or ""),
                "status": "pending",
            }
    return detail_by_track, pending


def _track_sort_key(track_id: str) -> float:
    try:
        return float(track_id)
    except (TypeError, ValueError):
        return 0.0


def _load_direct_zepp_client():
    if str(ZEPP_CLI_DIR) not in sys.path:
        sys.path.insert(0, str(ZEPP_CLI_DIR))
    import zepp_health
    return zepp_health._load_client()


def backfill_workout_details(
    data_dir: Path | None = None,
    *,
    limit: int | None = None,
    checkpoint_every: int = 25,
    delay_seconds: float = 0.12,
    retry_failed: bool = False,
    client: Any = None,
) -> dict[str, Any]:
    """Fetch pending workout_detail payloads from Zepp cloud using a single keep-alive session."""
    import requests as _requests

    target_dir = Path(data_dir) if data_dir is not None else DATA_DIR
    history_payload = safe_load_json(target_dir / "workout_history.json")
    summary_items = (history_payload.get("data") or {}).get("summary") or [] if isinstance(history_payload, dict) else []
    prior_details = safe_load_json(target_dir / "workout_details.json")
    detail_by_track, pending = _prepare_workout_detail_queue(summary_items, prior_details)

    eligible_tracks = sorted(
        (
            track
            for track, item in pending.items()
            if retry_failed or item.get("last_error") != "detail_fetch_failed"
        ),
        key=_track_sort_key,
        reverse=True,
    )
    if limit is not None and limit > 0:
        eligible_tracks = eligible_tracks[:limit]

    if not eligible_tracks:
        detail_records = list(detail_by_track.values())
        return {
            "processed": 0,
            "completed": 0,
            "failed": 0,
            "total_items": len(detail_records),
            "remaining_pending": sum(1 for item in detail_records if item.get("status") != "complete"),
            "collection_complete": not any(item.get("status") != "complete" for item in detail_records),
        }

    zepp_client = client if client is not None else _load_direct_zepp_client()
    completed = 0
    failed = 0
    processed = 0
    checkpoint_step = max(1, checkpoint_every)

    def _flush_checkpoint() -> dict[str, Any]:
        records = list(detail_by_track.values())
        payload = {
            "items": records,
            "collection_complete": not any(item.get("status") != "complete" for item in records),
        }
        details_path = target_dir / "workout_details.json"
        existing = safe_load_json(details_path)
        merged = merge_health_payload(existing, payload) if isinstance(existing, dict) else payload
        atomic_write_json(details_path, merged)
        return merged

    total = len(eligible_tracks)
    for idx, track in enumerate(eligible_tracks, 1):
        item = dict(pending[track])
        try:
            detail = zepp_client.sport_detail(track, "run", str(item.get("source") or ""))
        except _requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else None
            if status_code in (401, 403):
                _flush_checkpoint()
                raise ZeppAuthenticationError("Autenticação Zepp rejeitada durante backfill de workout_details; progresso salvo.") from exc
            detail = {"error": "request_failed", "error_code": status_code}
        except (_requests.RequestException, ValueError):
            detail = {"error": "request_failed"}

        if isinstance(detail, dict) and not detail.get("error"):
            item.update({"detail": detail, "status": "complete"})
            item.pop("last_error", None)
            completed += 1
        else:
            item["status"] = "pending"
            item["last_error"] = "detail_fetch_failed"
            failed += 1
        detail_by_track[track] = item
        processed += 1

        if processed % checkpoint_step == 0:
            _flush_checkpoint()
            print(f"  🏋️  workout_details backfill [{idx}/{total}] ok={completed} failed={failed}", flush=True)
        if delay_seconds > 0 and idx < total:
            time.sleep(delay_seconds)

    merged = _flush_checkpoint()
    records = merged.get("items", []) if isinstance(merged, dict) else []
    remaining_pending = sum(1 for item in records if isinstance(item, dict) and item.get("status") != "complete")
    return {
        "processed": processed,
        "completed": completed,
        "failed": failed,
        "total_items": len(records),
        "remaining_pending": remaining_pending,
        "collection_complete": bool(merged.get("collection_complete")) if isinstance(merged, dict) else False,
    }


def _fetch_optional_event_streams(
    enabled: set[str], start_iso: str, end_iso: str, timezone_name: str,
) -> dict[str, dict]:
    results: dict[str, dict] = {}
    fetchers = {
        "spo2_all": lambda: _fetch_user_events_chunks("spo2-all", start_iso, end_iso, timezone_name),
        "food": lambda: _fetch_v2_events_chunks("food", start_iso, end_iso, timezone_name),
        "lactate_threshold": lambda: _fetch_v2_events_chunks("lactate-threshold", start_iso, end_iso, timezone_name),
        "charge_insight": lambda: _fetch_v2_events_chunks("charge-insight", start_iso, end_iso, timezone_name),
    }
    for stream in ("spo2_all", "food", "lactate_threshold", "charge_insight"):
        if stream not in enabled:
            continue
        try:
            results[stream] = fetchers[stream]()
        except ZeppAuthenticationError:
            raise
        except Exception:
            # Optional endpoint failure is visible in per-stream metadata and
            # must not prevent the remaining streams from being collected.
            results[stream] = {
                "items": [], "error": "optional_fetch_failed",
                "error_code": "optional_fetch_failed", "collection_complete": False,
            }
    return results


def fetch_all_data(
    days: int | None = None,
    mode: str = "custom",
    enabled_streams: set[str] | list[str] | tuple[str, ...] | None = None,
) -> dict:
    """Fetch all available data types and save to disk."""
    enabled_optional_streams = resolve_enabled_optional_streams(enabled_streams)
    previous_manifest = _read_previous_manifest()
    results = {}
    start_time = time.time()

    if mode == "incremental":
        fetch_days = days if days is not None else calculate_incremental_days(DATA_DIR / "metadata.json")
    elif mode == "full":
        fetch_days = days if days is not None else 365
    else:
        fetch_days = max(1, days if days is not None else 14)
    start_iso, end_iso, timezone_name = _collection_window(fetch_days)

    # ── Heart Rate ──────────────────────────────────────────────────
    print(f"  ❤️  Heart rate (last {fetch_days}d)...", end=" ", flush=True)
    hr = _fetch_bounded_route_chunks("heart-rate", start_iso, end_iso, timezone_name, limit=1000)
    save_json(hr, "heart_rate.json")
    hr_count = len(hr.get("items", []))
    print(f"{hr_count} samples")
    results["heart_rate"] = hr

    # ── Band Data (sleep + steps) ───────────────────────────────────
    print(f"  😴 Sleep & steps (band-data, last {fetch_days}d)...", end=" ", flush=True)
    band = _fetch_bounded_route_chunks("band-data", start_iso, end_iso, timezone_name, limit=1000)
    save_json(band, "band_data.json")
    band_count = len(band.get("data", []))
    print(f"{band_count} days")
    results["band_data"] = band

    # ── Training Load ──────────────────────────────────────────────
    print(f"  🏋️  Training load (last {fetch_days}d)...", end=" ", flush=True)
    load = run_zepp_cmd("sport-load", "--days", str(fetch_days))
    save_json(load, "training_load.json")
    load_count = len(load.get("items", []))
    print(f"{load_count} days")
    results["training_load"] = load

    # ── Workout History ──────────────────────────────────────────
    # NOTE: Zepp API only exposes /v1/sport/run/history.json, but it returns
    # ALL workout types (running, strength, cycling, walking, etc.)
    # distinguished by the "type" field in each summary entry.
    print("  🏃 Workout history...", end=" ", flush=True)
    stop_track_id = int(datetime.now(timezone.utc).timestamp())
    latest_track_id = get_latest_workout_track_id(DATA_DIR) if mode == "incremental" else None
    if latest_track_id:
        # Sobreposição de dois dias para treinos sincronizados com atraso.
        start_track_id = max(0, latest_track_id - (2 * 86400))
    elif mode == "full":
        start_track_id = 0
    else:
        start_track_id = max(0, stop_track_id - fetch_days * 86400)
    workouts = _fetch_workout_history_chunks(start_track_id, stop_track_id)

    save_json(workouts, "workout_history.json")
    w_count = len((workouts.get("data") or {}).get("summary") or [])
    print(f"{w_count} workouts")
    results["workout_history"] = workouts
    summary_items = (workouts.get("data") or {}).get("summary") or []
    details_path = DATA_DIR / "workout_details.json"
    prior_details = safe_load_json(details_path)
    detail_by_track, pending = _prepare_workout_detail_queue(summary_items, prior_details)
    if "workout_details" in enabled_optional_streams:
        tracks_to_fetch = list(pending)[:25]
        for track in tracks_to_fetch:
            item = pending[track]
            detail = run_zepp_cmd(
                "workout-detail",
                "--track-id",
                track,
                "--sport",
                "run",
                "--source",
                str(item.get("source") or ""),
            )
            if detail.get("error"):
                item["status"] = "pending"
                item["last_error"] = "detail_fetch_failed"
            else:
                item.update({"detail": detail, "status": "complete"})
                item.pop("last_error", None)
            detail_by_track[track] = item
        detail_records = list(detail_by_track.values())
        collection_complete = not any(item.get("status") != "complete" for item in detail_records)
        detail_payload = {"items": detail_records, "collection_complete": collection_complete}
        prior_unchanged = (
            not tracks_to_fetch
            and not pending
            and details_path.is_file()
            and isinstance(prior_details, dict)
            and bool(prior_details.get("collection_complete")) is collection_complete
            and isinstance(prior_details.get("items"), list)
            and len(prior_details["items"]) == len(detail_records)
        )
        if not prior_unchanged:
            save_json(detail_payload, "workout_details.json")
        results["workout_details"] = detail_payload

    # ── Stress / HRV / Readiness ────────────────────────────────────
    print(f"  🧘 Stress/HRV/Readiness (last {fetch_days}d)...", end=" ", flush=True)
    readiness = _fetch_v2_events_chunks("readiness", start_iso, end_iso, timezone_name)
    stress = _fetch_v2_events_chunks("stress", start_iso, end_iso, timezone_name)
    hrv = _fetch_v2_events_chunks("hrv-rmssd", start_iso, end_iso, timezone_name)
    respiratory = _fetch_v2_events_chunks("respiratory", start_iso, end_iso, timezone_name)
    blood_pressure = _fetch_v2_events_chunks("blood-pressure", start_iso, end_iso, timezone_name)
    save_json(readiness, "readiness.json")
    save_json(stress, "stress.json")
    save_json(hrv, "hrv.json")
    save_json(respiratory, "respiratory.json")
    save_json(blood_pressure, "blood_pressure.json")
    r_count = len(readiness.get("items", []))
    s_count = len(stress.get("items", []))
    h_count = len(hrv.get("items", []))
    rr_count = len(respiratory.get("items", []))
    bp_count = len(blood_pressure.get("items", []))
    print(f"R:{r_count} S:{s_count} HRV:{h_count} RR:{rr_count} BP:{bp_count}")
    results["readiness"] = readiness
    results["stress"] = stress
    results["hrv"] = hrv
    results["respiratory"] = respiratory
    results["blood_pressure"] = blood_pressure

    # ── User timeline metrics ──────────────────────────────────────
    print(f"  🫁 SpO₂/ODI/OSA/PAI (last {fetch_days}d)...", end=" ", flush=True)
    spo2 = _fetch_user_events_chunks("spo2", start_iso, end_iso, timezone_name)
    pai = _fetch_user_events_chunks("pai", start_iso, end_iso, timezone_name)
    all_day_stress = _fetch_user_events_chunks("all-day-stress", start_iso, end_iso, timezone_name)
    spo2_odi = _fetch_user_events_day_chunks("spo2-odi", start_iso, end_iso, timezone_name)
    spo2_osa = _fetch_user_events_day_chunks("spo2-osa", start_iso, end_iso, timezone_name)
    for data_type, payload in (
        ("spo2", spo2),
        ("pai", pai),
        ("all_day_stress", all_day_stress),
        ("spo2_odi", spo2_odi),
        ("spo2_osa", spo2_osa),
    ):
        save_json(payload, f"{data_type}.json")
        results[data_type] = payload

    optional_event_payloads = _fetch_optional_event_streams(
        enabled_optional_streams, start_iso, end_iso, timezone_name,
    )
    for stream, payload in optional_event_payloads.items():
        save_json(payload, f"{stream}.json")
        results[stream] = payload
    print(
        f"SpO₂:{len(spo2.get('items', []))} ODI:{len(spo2_odi.get('items', []))} "
        f"OSA:{len(spo2_osa.get('items', []))} PAI:{len(pai.get('items', []))}"
    )

    # ── Temperature ─────────────────────────────────────────────────
    print(f"  🌡️  Skin temperature (last {fetch_days}d)...", end=" ", flush=True)
    temp = run_zepp_cmd("temperature", "--days", str(fetch_days), "--raw")
    save_json(temp, "temperature.json")
    t_count = len(temp.get("items", []))
    print(f"{t_count} samples")
    results["temperature"] = temp

    # ── Weight ──────────────────────────────────────────────────────
    print("  ⚖️  Weight records...", end=" ", flush=True)
    weight_days = max(fetch_days, 90)
    weight_start, weight_end, weight_timezone = _collection_window(weight_days)
    weight = _fetch_bounded_route_chunks("weight", weight_start, weight_end, weight_timezone, limit=300, chunk_days=30)
    save_json(weight, "weight.json")
    w_count = len(weight.get("items", []))
    print(f"{w_count} records")
    results["weight"] = weight

    # ── VO2 Max ─────────────────────────────────────────────────────
    print("  🫁 VO2 Max...", end=" ", flush=True)
    vo2 = run_zepp_cmd("vo2", "--days", str(max(fetch_days, 365)))
    save_json(vo2, "vo2_max.json")
    v_count = len(vo2.get("items", []))
    print(f"{v_count} records")
    results["vo2_max"] = vo2

    # ── Body Battery ────────────────────────────────────────────────
    print(f"  🔋 Body battery (last {fetch_days}d)...", end=" ", flush=True)
    battery = _fetch_v2_events_chunks("body-battery", start_iso, end_iso, timezone_name)
    save_json(battery, "body_battery.json")
    b_count = len(battery.get("items", []))
    print(f"{b_count} samples")
    results["body_battery"] = battery

    elapsed = time.time() - start_time

    # Save metadata, validation and snapshot comparison.
    fetched_at = datetime.now(timezone.utc).isoformat()
    data_types = list(results.keys())
    sample_counts = {
        data_type: _payload_record_count(data_type, payload)
        for data_type, payload in results.items()
    }
    stream_stats = {}
    for data_type, payload in results.items():
        stream_stats[data_type] = _stream_stats_entry(data_type, payload)
    for stream in OPTIONAL_COLLECTOR_STREAMS - enabled_optional_streams:
        stream_stats[stream] = {
            "status": "disabled",
            "received_count": 0,
            "accepted_count": 0,
            "rejected_count": 0,
            "duplicate_count": 0,
            "error_code": "subtype_limited" if stream == "spo2_all" else "not_enabled",
        }
    manifest_data_types = list(data_types)
    for stream in sorted(OPTIONAL_COLLECTOR_STREAMS - enabled_optional_streams):
        if (DATA_DIR / f"{stream}.json").is_file() and stream not in manifest_data_types:
            manifest_data_types.append(stream)
    current_manifest = build_data_manifest(DATA_DIR, fetched_at, fetch_days, manifest_data_types)
    archived_snapshots = archive_snapshot_payloads(DATA_DIR, current_manifest)
    validation = validate_payloads(results)
    snapshot_diff = diff_manifests(previous_manifest, current_manifest)
    meta = {
        "fetched_at": fetched_at,
        "mode": mode,
        "days": fetch_days,
        "elapsed_seconds": round(elapsed, 1),
        "data_types": data_types,
        "sample_counts": sample_counts,
        "stream_stats": stream_stats,
        "enabled_optional_streams": sorted(enabled_optional_streams),
        "manifest": "manifest.json",
        "snapshot_diff": "snapshot_diff.json",
        "timezone": timezone_name,
        "validation": validation,
        "snapshot_diff_summary": snapshot_diff,
        "snapshots_archived": archived_snapshots,
    }
    atomic_write_json(DATA_DIR / "metadata.json", meta)
    _save_manifest(current_manifest)
    atomic_write_json(DATA_DIR / "snapshot_diff.json", snapshot_diff)

    if validation["status"] != "valid":
        print(
            f"[WARN] Snapshot validation: {validation['status']} "
            f"({validation['error_count']} errors, {validation['warning_count']} warnings)",
            file=sys.stderr,
        )
    if snapshot_diff["status"] != "unchanged":
        print(f"[INFO] Snapshot diff: {snapshot_diff['status']}")

    results["_meta"] = meta
    return results


def generate_summary(data_dir: Path | None = None) -> str:
    """Generate a human-readable summary from saved data files."""
    d = data_dir or DATA_DIR
    lines = []
    lines.append("═" * 60)
    lines.append("  📊 RESUMO AMAZFIT / ZEPP")
    lines.append("═" * 60)

    # Metadata
    meta_path = d / "metadata.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text())
        lines.append(f"  Última coleta: {meta.get('fetched_at', '?')}")
        lines.append(f"  Período: últimos {meta.get('days', '?')} dias")
        lines.append("")

    # Heart rate
    hr_path = d / "heart_rate.json"
    if hr_path.is_file():
        hr = json.loads(hr_path.read_text())
        items = hr.get("items", [])
        if items:
            resting = [i for i in items if i.get("type") == 1 or i.get("subType") == "resting"]
            latest_resting = resting[-1].get("value") if resting else "N/A"
            hr_values = [i.get("value") for i in items if i.get("value")]
            avg_hr = sum(hr_values) / len(hr_values) if hr_values else 0
            lines.append(f"  ❤️  FC Repouso: {latest_resting} bpm | Média: {avg_hr:.0f} bpm | {len(items)} amostras")

    # Band data (sleep + steps)
    band_path = d / "band_data.json"
    if band_path.is_file():
        band = json.loads(band_path.read_text())
        data_list = band.get("data", [])
        if data_list:
            lines.append(f"  😴 Sono + Passos: {len(data_list)} dias registrados")

    # Steps from band data (decode the base64 summary)
    steps_by_day = _extract_steps_sleep(band_path)
    if steps_by_day:
        recent = steps_by_day[-7:]  # last 7 days (already a list of tuples)
        lines.append("")
        lines.append("  ┌─ Últimos 7 dias ─────────────────────────────────┐")
        lines.append("  │ Data        │ Passos   │ Sono     │ Horas dormidas │")
        lines.append("  ├─────────────┼──────────┼──────────┼─────────────────┤")
        for day_str, info in recent:
            steps = info.get("steps", 0)
            sleep_min = info.get("sleep_min", 0)
            sleep_h = sleep_min // 60
            sleep_m = sleep_min % 60
            lines.append(f"  │ {day_str} │ {steps:>7,} │ {sleep_min:>4}min  │ {sleep_h}h{sleep_m:02d}m        │")
        lines.append("  └──────────────────────────────────────────────────┘")

    # Training load
    load_path = d / "training_load.json"
    if load_path.is_file():
        load = json.loads(load_path.read_text())
        items = load.get("items", [])
        if items:
            recent_load = items[-1] if items else {}
            lines.append(f"  🏋️  Carga de treino recente: {recent_load.get('currnetDayTrainLoad', 'N/A')}")

    # Weight
    weight_path = d / "weight.json"
    if weight_path.is_file():
        w = json.loads(weight_path.read_text())
        items = w.get("items", [])
        if items:
            # Weight values are nested in summary.weight
            weights = []
            for it in items:
                s = it.get("summary", {})
                wt = s.get("weight") if s else it.get("value")
                if wt:
                    weights.append(float(wt))
            if weights:
                latest_w = weights[-1]
                first_w = weights[0] if len(weights) > 1 else latest_w
                lines.append(f"  ⚖️  Peso atual: {latest_w:.1f} kg | Meta: 75 kg (de 90 kg)")

    lines.append("")
    lines.append("═" * 60)
    return "\n".join(lines)


def _extract_steps_sleep(band_path: Path) -> list[tuple[str, dict]]:
    """Extract steps and sleep summary from band_data.json."""
    import base64

    if not band_path.is_file():
        return []
    try:
        band = json.loads(band_path.read_text())
        data_list = band.get("data", [])
        result = []
        for entry in data_list:
            date_str = entry.get("date_time", entry.get("date", ""))
            summary_b64 = entry.get("summary", "")
            if not summary_b64:
                continue
            try:
                raw = base64.b64decode(summary_b64).decode("utf-8")
                summary = json.loads(raw)
            except Exception:
                continue

            steps = summary.get("stp", {}).get("ttl", 0)
            sleep = summary.get("slp", {})
            sleep_min = (
                sleep.get("dp", 0) + sleep.get("lt", 0) + sleep.get("dt", 0)
            )  # deep + light + REM

            result.append((date_str, {"steps": steps, "sleep_min": sleep_min, "raw": summary}))
        return sorted(result, key=lambda x: x[0])
    except Exception:
        return []


def main():
    parser = argparse.ArgumentParser(description="Hermes ↔ Amazfit/Zepp Data Fetcher")
    parser.add_argument("--days", type=int, default=None, help="Quantidade exata de dias a buscar")
    parser.add_argument("--incremental", action="store_true", help="Sync incremental baseado no último sucesso + overlap")
    parser.add_argument("--full", action="store_true", help="Full sync dos últimos 365 dias")
    parser.add_argument("--all", action="store_true", help="Fetch all available data types")
    parser.add_argument("--summary", action="store_true", help="Print summary from saved data")
    parser.add_argument("--check", action="store_true", help="Check if config is set up")
    parser.add_argument("--output-dir", type=str, help="Override data directory")
    parser.add_argument("--enable-stream", action="append", choices=sorted(OPTIONAL_COLLECTOR_STREAMS),
                        help="Ativa um coletor opcional validado (pode repetir; por padrão nenhum é ativado)")
    parser.add_argument("--backfill-workout-details", action="store_true",
                        help="Executa backfill persistente de workout_details pendentes via sessão HTTP única")
    parser.add_argument("--workout-details-limit", type=int, default=None,
                        help="Limite máximo de treinos pendentes por execução no backfill de workout_details")
    parser.add_argument("--detail-delay", type=float, default=0.12,
                        help="Pausa em segundos entre chamadas no backfill de workout_details")
    parser.add_argument("--retry-failed-details", action="store_true",
                        help="Tenta novamente itens marcados com detail_fetch_failed")
    args = parser.parse_args()

    if args.output_dir:
        global DATA_DIR
        DATA_DIR = Path(args.output_dir)
        DATA_DIR.mkdir(parents=True, exist_ok=True)

    if args.backfill_workout_details:
        if not check_config():
            print("❌ Zepp config not found!", file=sys.stderr)
            sys.exit(1)
        summary = backfill_workout_details(
            DATA_DIR,
            limit=args.workout_details_limit,
            delay_seconds=max(0.0, args.detail_delay),
            retry_failed=args.retry_failed_details,
        )
        print(json.dumps(summary, ensure_ascii=False))
        return

    if args.check:
        if check_config():
            cfg = load_config()
            uid = cfg.get("user_id", "???")
            host = cfg.get("host", "???")
            print(f"✅ Config OK — user_id={uid}, host={host}")
        else:
            print("❌ Config MISSING — run 'python zepp_health.py init <capture.har>' first")
            print("   See: ~/hermes-amazfit/INSTRUCOES_TOKEN.md")
        return

    if args.summary:
        print(generate_summary(DATA_DIR))
        return

    if not check_config():
        print("❌ Zepp config not found!", file=sys.stderr)
        print("   First, capture your token → run 'python zepp_health.py init capture.har'", file=sys.stderr)
        print("   See: ~/hermes-amazfit/INSTRUCOES_TOKEN.md", file=sys.stderr)
        sys.exit(1)

    mode = "incremental" if args.incremental else ("full" if args.full else ("custom" if args.days is not None else "incremental"))
    days = args.days

    print(f"\n📡 Fetching Amazfit/Zepp data (mode={mode}, days={days or 'auto'})...")
    print("─" * 50)
    results = fetch_all_data(days=days, mode=mode, enabled_streams=args.enable_stream or None)
    meta = results["_meta"]
    print("─" * 50)
    print(f"✅ Done in {meta['elapsed_seconds']}s — status: {meta.get('mode', mode)} — data saved to {DATA_DIR}")
    print()

    # Print summary
    print(generate_summary(DATA_DIR))


if __name__ == "__main__":
    main()
