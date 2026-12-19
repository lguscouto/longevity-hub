"""
Importador de dados do projeto Google Health Hub (Google Health API v4 / Health Connect)
para o repositório Longevidade.

Retorna um dicionário estruturado (ImportResult) com diagnóstico completo:
  - records_read: registros encontrados nos arquivos JSON ou retornados pela API
  - records_inserted: registros efetivamente upsertados no banco
  - records_rejected: registros ignorados (sem dados úteis)
  - source_path: caminho do diretório de dados utilizado
  - status: "SUCESSO" | "ERRO" | "AVISO"
  - summary: descrição textual resumida
  - exception_type: tipo da exceção (None em caso de sucesso)
  - exception_message: mensagem da exceção (None em caso de sucesso)
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from longevidade.db.repository import LongevityRepository
from longevidade.ingestion.google_health_client import GoogleHealthClient
from longevidade.ingestion.google_deletions import process_deletions


def _parse_timestamp_to_date_str(ts_ms: str | int | float) -> str | None:
    try:
        ts_sec = float(ts_ms) / 1000.0 if float(ts_ms) > 10_000_000_000 else float(ts_ms)
        return datetime.fromtimestamp(ts_sec, timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return None


def trigger_google_cloud_fetch(google_backend_dir: Path, days: int = 30) -> None:
    """Aciona o cliente do Google Health API para baixar retroativamente os dados da nuvem."""
    try:
        gh_client = GoogleHealthClient()
        if gh_client.is_authenticated():
            gh_client.fetch_daily_metrics_summary(days=days)
    except Exception:
        pass


def _make_result(
    records_read: int,
    records_inserted: int,
    records_rejected: int,
    source_path: Path,
    status: str,
    summary: str,
    exception_type: str | None = None,
    exception_message: str | None = None,
) -> Dict[str, Any]:
    return {
        "records_read": records_read,
        "records_inserted": records_inserted,
        "records_rejected": records_rejected,
        "source_path": str(source_path),
        "status": status,
        "summary": summary,
        "exception_type": exception_type,
        "exception_message": exception_message,
    }


def sync_google_health_api(
    repo: LongevityRepository,
    days: int = 30,
    client: Optional[GoogleHealthClient] = None,
    selected_types: Optional[list[str]] = None,
) -> Dict[str, Any]:
    """Sincroniza dados diretamente da Google Health API v4 para a camada raw e daily_metrics."""
    gh_client = client or GoogleHealthClient()
    if not gh_client.is_authenticated():
        reason = "Google Health API não autenticada."
        if gh_client.is_reauthentication_required():
            reason = "Reautenticação necessária para o Google Health."

        result = _make_result(
            records_read=0,
            records_inserted=0,
            records_rejected=0,
            source_path=gh_client.token_path,
            status="AVISO",
            summary=reason,
            exception_type="MISSING_CONFIGURATION",
        )
        repo.log_pipeline_run("GoogleHealthAPI", 0, result["status"], result["summary"])
        return result

    pending_deletions = process_deletions(repo, gh_client)
    try:
        records, errors = gh_client.fetch_daily_metrics_summary(
            days=days,
            selected_types=selected_types,
            prefer_rollup=True,
            include_extended_types=(selected_types is None),
        )
    except TypeError:
        records, errors = gh_client.fetch_daily_metrics_summary(days=days, selected_types=selected_types)
    if pending_deletions:
        errors = [*errors, "Exclusões pendentes de verificação."]

    raw_points = getattr(gh_client, "last_collected_raw_points", [])
    metric_metadata = getattr(gh_client, "last_collected_metric_provenance", {})

    pending = []
    rejected = 0
    now_iso = datetime.now(timezone.utc).isoformat()
    metadata_keys = {
        "date_ref",
        "source",
        "source_platform",
        "source_device",
        "provider",
        "sleep_start",
        "sleep_end",
        "vo2_max_measured_at",
        "hrv_method",
        "hrv_source",
    }
    for rec in records:
        if len(rec) > 2:
            date_ref = rec.get("date_ref")
            quality_items: list[Dict[str, Any]] = []
            if date_ref:
                for metric_key, val in rec.items():
                    if metric_key in metadata_keys or val is None:
                        continue
                    quality_items.append({
                        "date_ref": date_ref,
                        "metric_key": metric_key,
                        "source": str(rec.get("source") or "GoogleHealthAPI"),
                        "observed_at": now_iso,
                        "sample_count": None,
                        "coverage_pct": None,
                        "quality_status": "not_verifiable",
                        "warnings": [],
                        "method": "google_health_v4",
                        "original_reference": "https://health.googleapis.com/v4",
                        "parser_version": "google-health-v4",
                        **metric_metadata.get((date_ref, metric_key), {}),
                    })
            pending.append((rec, quality_items))
        else:
            rejected += 1

    inserted, raw_inserted = repo.project_daily_import(pending, raw_points)
    status = "SUCESSO" if not errors else ("AVISO" if inserted > 0 or raw_inserted > 0 else "ERRO")
    summary = f"Sincronizados {inserted} registros da Google Health API v4 ({len(records)} lidos"
    if raw_inserted > 0:
        summary += f", {raw_inserted} pontos brutos arquivados"
    summary += ")"
    if errors:
        summary += f" | {len(errors)} erro(s) na consulta ao provedor."

    try:
        repo.upsert_google_health_sync_state(
            data_type="all",
            last_successful_sync=now_iso if inserted > 0 else None,
            last_attempt=now_iso,
            records_imported=inserted,
            last_error="Falha na consulta ao Google Health." if errors else None,
        )
    except Exception:
        pass

    result = _make_result(
        records_read=len(records),
        records_inserted=inserted,
        records_rejected=rejected,
        source_path=gh_client.token_path,
        status=status,
        summary=summary,
        exception_type="API_WARNING" if errors else None,
        exception_message="Falha na consulta ao Google Health." if errors else None,
    )
    result["raw_inserted"] = raw_inserted
    repo.log_pipeline_run("GoogleHealthAPI", inserted, result["status"], result["summary"])
    try:
        repo.sync_latest_profile_weight()
    except Exception:
        pass
    return result


def import_google_health_data(
    google_data_dir: str | Path,
    repo: LongevityRepository,
) -> Dict[str, Any]:
    """Processa arquivos JSON de exportação ou sincronizados do Google Health/Fit."""
    data_dir = Path(google_data_dir)
    if not data_dir.exists():
        result = _make_result(
            records_read=0,
            records_inserted=0,
            records_rejected=0,
            source_path=data_dir,
            status="AVISO",
            summary="O diretório da fonte local do Google Health não existe.",
            exception_type="MISSING_CONFIGURATION",
        )
        repo.log_pipeline_run("GoogleHealth", 0, result["status"], result["summary"])
        return result

    google_backend_dir = data_dir.parent / "backend"
    if google_backend_dir.exists():
        trigger_google_cloud_fetch(google_backend_dir, days=30)

    daily_records: Dict[str, Dict[str, Any]] = {}
    file_references: dict[tuple[str, str], str] = {}
    file_hashes: dict[Path, str] = {}
    all_errors: list[str] = []
    total_bucket_errors = 0

    def get_or_create(date_str: str) -> Dict[str, Any]:
        if date_str not in daily_records:
            daily_records[date_str] = {"date_ref": date_str, "source": "GoogleHealth"}
        return daily_records[date_str]

    def read_export(path: Path):
        content = path.read_bytes()
        file_hashes[path] = "sha256:" + hashlib.sha256(content).hexdigest()
        return json.loads(content)

    def mark_file(path: Path, day: str, *keys: str) -> None:
        for key in keys:
            file_references[(day, key)] = file_hashes[path]

    # 0. Google Health v4 JSON Direto (google_health_daily.json)
    gh_v4_path = data_dir / "google_health_daily.json"
    gh_v4_read = 0
    if gh_v4_path.is_file():
        try:
            payload = read_export(gh_v4_path)
            if isinstance(payload, list):
                for item in payload:
                    dt_str = item.get("date_ref")
                    if dt_str:
                        rec = get_or_create(dt_str)
                        rec.update(item)
                        mark_file(gh_v4_path, dt_str, *(key for key, val in item.items() if val is not None))
                        gh_v4_read += 1
        except Exception as exc:
            all_errors.append(f"erro google_health_daily.json: {exc}")

    # 1. Passos (google_steps.json)
    steps_path = data_dir / "google_steps.json"
    steps_read = 0
    steps_errors = 0
    if steps_path.is_file():
        try:
            payload = read_export(steps_path)
            for b in payload.get("bucket", []):
                dt_str = _parse_timestamp_to_date_str(b.get("startTimeMillis", 0))
                if not dt_str:
                    all_errors.append("timestamp inválido em google_steps.json")
                    steps_errors += 1
                    continue
                steps_read += 1
                step_val = 0
                for ds in b.get("dataset", []):
                    for pt in ds.get("point", []):
                        for val in pt.get("value", []):
                            if "intVal" in val:
                                step_val += val["intVal"]
                            elif "fpVal" in val:
                                step_val += int(val["fpVal"])
                if step_val > 0:
                    get_or_create(dt_str)["steps"] = step_val
                    mark_file(steps_path, dt_str, "steps")
                else:
                    steps_errors += 1
                    all_errors.append(f"steps zerados para {dt_str}")
        except json.JSONDecodeError as exc:
            all_errors.append(f"JSON inválido google_steps.json: {exc}")
            total_bucket_errors += 1
        except Exception as exc:
            all_errors.append(f"erro google_steps.json: {exc}")
            total_bucket_errors += 1

    # 2. Pressão Arterial (google_blood_pressure.json)
    bp_path = data_dir / "google_blood_pressure.json"
    bp_read = 0
    bp_errors = 0
    if bp_path.is_file():
        try:
            payload = read_export(bp_path)
            for b in payload.get("bucket", []):
                dt_str = _parse_timestamp_to_date_str(b.get("startTimeMillis", 0))
                if not dt_str:
                    all_errors.append("timestamp inválido em google_blood_pressure.json")
                    bp_errors += 1
                    continue
                bp_read += 1
                for ds in b.get("dataset", []):
                    for pt in ds.get("point", []):
                        vals = pt.get("value", [])
                        if len(vals) >= 2:
                            sys_v = vals[0].get("fpVal") or vals[0].get("intVal")
                            dia_v = vals[1].get("fpVal") or vals[1].get("intVal")
                            if sys_v and dia_v:
                                rec = get_or_create(dt_str)
                                rec["systolic_bp"] = int(sys_v)
                                rec["diastolic_bp"] = int(dia_v)
                                mark_file(bp_path, dt_str, "systolic_bp", "diastolic_bp")
                            else:
                                bp_errors += 1
                                all_errors.append(f"PA incompleta para {dt_str}")
                        else:
                            bp_errors += 1
                            all_errors.append(f"poucos valores de PA para {dt_str}")
        except json.JSONDecodeError as exc:
            all_errors.append(f"JSON inválido google_blood_pressure.json: {exc}")
            total_bucket_errors += 1
        except Exception as exc:
            all_errors.append(f"erro google_blood_pressure.json: {exc}")
            total_bucket_errors += 1

    # 3. Frequência Cardíaca (google_heart.json)
    heart_path = data_dir / "google_heart.json"
    heart_read = 0
    heart_errors = 0
    if heart_path.is_file():
        try:
            payload = read_export(heart_path)
            for b in payload.get("bucket", []):
                dt_str = _parse_timestamp_to_date_str(b.get("startTimeMillis", 0))
                if not dt_str:
                    all_errors.append("timestamp inválido em google_heart.json")
                    heart_errors += 1
                    continue
                heart_read += 1
                for ds in b.get("dataset", []):
                    for pt in ds.get("point", []):
                        for val in pt.get("value", []):
                            hr = val.get("fpVal") or val.get("intVal")
                            if hr:
                                get_or_create(dt_str)["rhr_bpm"] = float(hr)
                                mark_file(heart_path, dt_str, "rhr_bpm")
                            else:
                                heart_errors += 1
                                all_errors.append(f"FC zerada para {dt_str}")
        except json.JSONDecodeError as exc:
            all_errors.append(f"JSON inválido google_heart.json: {exc}")
            total_bucket_errors += 1
        except Exception as exc:
            all_errors.append(f"erro google_heart.json: {exc}")
            total_bucket_errors += 1

    # Contagem final
    records_read = steps_read + bp_read + heart_read + gh_v4_read
    total_errors = steps_errors + bp_errors + heart_errors + total_bucket_errors

    pending = []
    records_rejected = 0
    observed_at = datetime.now(timezone.utc).isoformat()
    metadata_keys = {
        "date_ref", "source", "source_device", "source_platform", "provider",
        "sleep_start", "sleep_end", "vo2_max_measured_at", "hrv_method", "hrv_source",
    }
    for dt_str, rec in daily_records.items():
        if len(rec) > 2:
            quality_items = [
                {
                    "date_ref": dt_str,
                    "metric_key": metric_key,
                    "source": str(rec.get("source") or "GoogleHealth"),
                    "observed_at": observed_at,
                    "sample_count": None,
                    "coverage_pct": None,
                    "quality_status": "not_verifiable",
                    "warnings": ["Importação de arquivo sem cobertura de medição verificável."],
                    "method": "google_health_file_import",
                    "original_reference": file_references.get((dt_str, metric_key)),
                    "parser_version": "google-health-file",
                }
                for metric_key, value in rec.items()
                if metric_key not in metadata_keys and value is not None
            ]
            pending.append((rec, quality_items))
        else:
            records_rejected += 1

    records_inserted, _ = repo.project_daily_import(pending)
    log_summary = f"Importados/Reconciliados {records_inserted} registros do Google Health ({records_rejected} rejeitados de {len(daily_records)} datas)"
    if total_errors:
        log_summary += f" | {total_errors} advertência(s) no processamento local."

    result = _make_result(
        records_read=records_read,
        records_inserted=records_inserted,
        records_rejected=records_rejected,
        source_path=data_dir,
        status="SUCESSO",
        summary=log_summary,
    )
    if total_errors > 0:
        result["exception_type"] = "ADVERTENCIA"
        result["exception_message"] = "; ".join(all_errors[:10]) if all_errors else None

    repo.log_pipeline_run("GoogleHealth", records_inserted, result["status"], result["summary"])
    try:
        repo.sync_latest_profile_weight()
    except Exception:
        pass
    return result
