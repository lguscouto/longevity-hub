"""Preview/apply/rollback Zepp HRV repairs using the preserved local snapshots.

Preview is read-only and the default. Applying changes creates a verified backup,
acquires the shared sync lock, and only updates dates with Zepp HRV provenance.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sqlite3
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
for import_root in (ROOT, ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))
from backend.app.config import get_db_path
from longevidade.backup import create_verified_backup
from longevidade.metrics.nightly_observations import select_zepp_rmssd
from longevidade.sync_lock import file_sync_lock


def _load_health_metrics(data_dir: Path):
    module_path = ROOT / "integrations" / "zepp" / "scripts" / "health_metrics.py"
    if not module_path.is_file():
        raise RuntimeError(f"Parser Zepp não encontrado em {module_path}")
    module_name = f"zepp_reconcile_health_metrics_{abs(hash(module_path.resolve()))}"
    existing = sys.modules.get(module_name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Não foi possível carregar o parser Zepp para reconciliação.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _record(data_dir: Path, ref: date) -> tuple[float | None, str | None]:
    result = _load_health_metrics(data_dir).build_zepp_daily_record(data_dir, ref)
    if result.get("hrv_rmssd_series"):
        samples = select_zepp_rmssd(result["hrv_rmssd_series"])
        if samples:
            return sum(sample[1] for sample in samples) / len(samples), "RMSSD_mean"
        value = result.get("hrv_sono_ms")
        return (float(value), "Zepp_sleep_summary") if value is not None else (None, None)
    if result.get("hrv_rmssd_media_ms") is not None:
        return float(result["hrv_rmssd_media_ms"]), "RMSSD_mean"
    if result.get("hrv_sono_ms") is not None:
        return float(result["hrv_sono_ms"]), "Zepp_sleep_summary"
    return None, None


def _affected_hrv_dates(data_dir: Path, start: date, end: date) -> set[str]:
    """Include wrong calendar dates created by the former seconds*1000 parser."""
    path = data_dir / "hrv.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return set()
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        return set()
    app_timezone = _load_health_metrics(data_dir).APP_TIMEZONE

    affected = { (start + timedelta(days=offset)).isoformat() for offset in range((end - start).days + 1) }
    for item in payload["items"]:
        value = item.get("value") if isinstance(item, dict) else None
        if not isinstance(value, dict) or not isinstance(value.get("samples"), list):
            continue
        try:
            raw_start = float(value.get("startTime", item.get("timestamp")))
        except (TypeError, ValueError):
            continue
        start_ms = raw_start if raw_start >= 10_000_000_000 else raw_start * 1000
        try:
            envelope_day = datetime.fromtimestamp(start_ms / 1000, app_timezone).date()
        except (OverflowError, OSError, ValueError):
            continue
        if not start <= envelope_day <= end:
            continue
        for sample in value["samples"]:
            if not isinstance(sample, dict):
                continue
            try:
                hrv = float(sample.get("hrv"))
                offset = float(sample.get("s"))
            except (TypeError, ValueError):
                continue
            if hrv <= 0 or offset < 0:
                continue
            for timestamp_ms in (start_ms + offset, start_ms + offset * 1000):
                try:
                    affected.add(datetime.fromtimestamp(timestamp_ms / 1000, app_timezone).date().isoformat())
                except (OverflowError, OSError, ValueError):
                    continue
    return affected


def _preview(conn: sqlite3.Connection, data_dir: Path, start: date, end: date) -> list[dict[str, Any]]:
    candidate_dates = sorted(_affected_hrv_dates(data_dir, start, end))
    rows = []
    for offset in range(0, len(candidate_dates), 500):
        chunk = candidate_dates[offset:offset + 500]
        placeholders = ",".join("?" for _ in chunk)
        rows.extend(conn.execute(f"""
            SELECT d.date_ref,d.hrv_ms,d.hrv_method,d.hrv_source,q.source AS quality_source,
                   q.quality_status,q.sample_count,q.coverage_pct,q.warnings_json,q.observed_at,
                   q.method,q.device_id,q.original_reference,q.parser_version
            FROM daily_metrics d
            JOIN daily_metric_quality q ON q.date_ref=d.date_ref AND q.metric_key='hrv_ms'
            WHERE d.date_ref IN ({placeholders})
              AND COALESCE(q.original_reference, '') NOT LIKE 'daily-observation:%'
            ORDER BY d.date_ref
        """, chunk).fetchall())
    changes = []
    references: dict[Path, str | None] = {}
    for row in rows:
        if row["quality_source"] != "Zepp":
            continue
        value, method = _record(data_dir, date.fromisoformat(row["date_ref"]))
        old = row["hrv_ms"]
        source = "HRVRMSSD/real_data" if method == "RMSSD_mean" else ("readiness/watch_score.sleepHRV" if method else None)
        if old == value and row["hrv_method"] == method and row["hrv_source"] == source:
            continue
        snapshot = data_dir / ("hrv.json" if method == "RMSSD_mean" else "readiness.json")
        if snapshot not in references:
            references[snapshot] = "sha256:" + hashlib.sha256(snapshot.read_bytes()).hexdigest() if snapshot.is_file() else None
        reference = references[snapshot] if method else None
        changes.append({"date_ref": row["date_ref"], "metric_key": "hrv_ms", "old_value": old,
                        "new_value": value, "old_method": row["hrv_method"], "new_method": method,
                        "old_source": row["hrv_source"], "new_source": source,
                        "old_quality": {"source": row["quality_source"], **{key: row[key] for key in (
                            "quality_status", "sample_count", "coverage_pct", "warnings_json", "observed_at",
                            "method", "device_id", "original_reference", "parser_version")}},
                        "new_quality": {"source": "Zepp", "quality_status": "unavailable" if value is None else "not_verifiable",
                                        "sample_count": 0 if value is None else None, "coverage_pct": None,
                                        "warnings_json": json.dumps(["HRV ausente no snapshot Zepp"] if value is None else ["Reconciliação Zepp HRV com seleção de dispositivo"]),
                                        "observed_at": row["observed_at"], "method": method, "device_id": None,
                                        "original_reference": reference, "parser_version": "zepp-hrv-reconcile-v2"},
                        "source": "Zepp", "reason": "reprocessar snapshot com parser RMSSD v1"})
    return changes


_QUALITY_FIELDS = (
    "source", "quality_status", "sample_count", "coverage_pct", "warnings_json", "observed_at",
    "method", "device_id", "original_reference", "parser_version",
)


def _write_quality(conn: sqlite3.Connection, day: str, quality: dict) -> None:
    # Older reconciliation logs contain only a subset of the quality fields.
    values = dict(quality)
    if "source" not in values and "quality_source" in values:
        values["source"] = values["quality_source"]
    fields = [key for key in _QUALITY_FIELDS if key in values]
    if fields:
        assignments = ", ".join(f"{key}=?" for key in fields)
        conn.execute(f"UPDATE daily_metric_quality SET {assignments} WHERE date_ref=? AND metric_key='hrv_ms'",
                     (*[values[key] for key in fields], day))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, help="Data inicial inclusiva (YYYY-MM-DD)")
    parser.add_argument("--end", type=date.fromisoformat, help="Data final inclusiva (YYYY-MM-DD)")
    parser.add_argument("--apply", action="store_true", help="Aplicar as diferenças depois de backup e lock")
    parser.add_argument("--rollback", help="Reverter um ID de reconciliação se o valor ainda não mudou")
    args = parser.parse_args()
    db_path = get_db_path()
    if not db_path.is_file():
        parser.error(f"Banco de dados não encontrado: {db_path}")

    if args.rollback:
        with file_sync_lock(db_path.parent / "sync.lock"):
            create_verified_backup(db_path, "Backup anterior à reversão de HRV Zepp")
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute("SELECT * FROM zepp_reconciliation_log WHERE id=? AND reverted_at IS NULL", (args.rollback,)).fetchone()
                if row is None:
                    raise RuntimeError("ID de reconciliação inexistente ou já revertido.")
                current = conn.execute("SELECT hrv_ms,hrv_method,hrv_source FROM daily_metrics WHERE date_ref=?", (row["date_ref"],)).fetchone()
                if current is None or current["hrv_ms"] != row["new_value"]:
                    raise RuntimeError("O valor foi alterado depois da reconciliação; reversão recusada.")
                with conn:
                    metadata = json.loads(row["old_metadata_json"] or "{}")
                    new_metadata = json.loads(row["new_metadata_json"] or "{}")
                    if current["hrv_method"] != new_metadata.get("hrv_method") or current["hrv_source"] != new_metadata.get("hrv_source"):
                        raise RuntimeError("A proveniência foi alterada depois da reconciliação; reversão recusada.")
                    conn.execute("UPDATE daily_metrics SET hrv_ms=?,hrv_method=?,hrv_source=? WHERE date_ref=?",
                                 (row["old_value"], metadata.get("hrv_method"), metadata.get("hrv_source"), row["date_ref"]))
                    quality = metadata.get("quality") or {}
                    current_quality = conn.execute("SELECT * FROM daily_metric_quality WHERE date_ref=? AND metric_key='hrv_ms'", (row["date_ref"],)).fetchone()
                    if (current_quality is None
                            or any(current_quality[key] != value for key, value in (new_metadata.get("quality") or {}).items()
                                   if key in _QUALITY_FIELDS)):
                        raise RuntimeError("A proveniência ou qualidade foi alterada depois da reconciliação; reversão recusada.")
                    _write_quality(conn, row["date_ref"], quality)
                    conn.execute("UPDATE zepp_reconciliation_log SET reverted_at=? WHERE id=?",
                                 (datetime.now(timezone.utc).isoformat(), args.rollback))
            finally:
                conn.close()
        print(json.dumps({"status": "reverted", "id": args.rollback}, ensure_ascii=False))
        return 0

    if args.start is None or args.end is None or args.end < args.start or (args.end - args.start).days > 3650:
        parser.error("Informe --start e --end em ordem cronológica, com no máximo dez anos.")
    data_dir = ROOT / "integrations" / "zepp" / "data"
    if not args.apply:
        conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            changes = _preview(conn, data_dir, args.start, args.end)
        finally:
            conn.close()
        print(json.dumps({"mode": "preview", "changes": changes}, ensure_ascii=False, indent=2))
        return 0

    with file_sync_lock(db_path.parent / "sync.lock"):
        create_verified_backup(db_path, "Backup anterior à reconciliação de HRV Zepp")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            changes = _preview(conn, data_dir, args.start, args.end)
            with conn:
                for change in changes:
                    conn.execute("""
                        UPDATE daily_metrics SET hrv_ms=?,hrv_method=?,hrv_source=? WHERE date_ref=?
                    """, (change["new_value"], change["new_method"], change["new_source"], change["date_ref"]))
                    quality = change["new_quality"]
                    _write_quality(conn, change["date_ref"], quality)
                    conn.execute("""
                        INSERT INTO zepp_reconciliation_log(id,date_ref,metric_key,old_value,new_value,old_source,new_source,reason,applied_at,old_metadata_json,new_metadata_json)
                        VALUES(?,?,'hrv_ms',?,?,?,?,?,?,?,?)
                    """, (str(uuid.uuid4()), change["date_ref"], change["old_value"], change["new_value"],
                          change.get("old_source"), change.get("new_source"), change["reason"], datetime.now(timezone.utc).isoformat(),
                          json.dumps({"hrv_method": change["old_method"], "hrv_source": change["old_source"], "quality": change["old_quality"]}),
                          json.dumps({"hrv_method": change["new_method"], "hrv_source": change["new_source"], "quality": quality})))
        finally:
            conn.close()
    print(json.dumps({"mode": "applied", "changes": changes}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
