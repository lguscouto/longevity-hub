import threading
import logging
import time
from datetime import date, datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any, Literal

from backend.app.config import get_db_path, ZEPP_DATA_DIR, GOOGLE_DATA_DIR, BASE_DIR
from backend.app.readiness_data import profile_local_date
from longevidade.db.schema import initialize_db
from longevidade.db.repository import LongevityRepository
from longevidade.ingestion.zepp_importer import import_zepp_data
from longevidade.ingestion.google_importer import import_google_health_data
from longevidade.sync_logging import append_sync_log
from longevidade.sync_status import SyncRun, get_sync_snapshot, record_sync_contention, sync_outcome, track_sync

router = APIRouter(prefix="/api/metrics", tags=["Metrics"])

_zepp_sync_lock = threading.Lock()
_zepp_sync_state: Dict[str, Any] = {
    "is_syncing": False,
    "started_at": None,
    "current_source": None,
    "source_statuses": {},
    "last_sync": None,
    "last_status": None,
    "last_error": None,
}


def _set_sync_progress(current_source: Optional[str], **source_statuses: str) -> None:
    """Publish the current source for the authenticated sync-status endpoint."""
    statuses = dict(_zepp_sync_state.get("source_statuses") or {})
    statuses.update(source_statuses)
    _zepp_sync_state["source_statuses"] = statuses
    _zepp_sync_state["current_source"] = current_source


def _sync_source_status(result: Any) -> str:
    outcome = sync_outcome(result)
    return {"success": "completed", "no_new_data": "completed", "not_configured": "skipped"}.get(outcome, outcome)


class DailyMetricInput(BaseModel):
    date_ref: str
    steps: Optional[int] = None
    calories: Optional[int] = None
    sleep_minutes: Optional[int] = None
    sleep_deep_min: Optional[int] = None
    sleep_light_min: Optional[int] = None
    sleep_rem_min: Optional[int] = None
    sleep_awake_min: Optional[int] = None
    sleep_start: Optional[str] = None
    sleep_end: Optional[str] = None
    rhr_bpm: Optional[float] = None
    rhr_protocol: Literal["awake_resting"] | None = None
    avg_hr_bpm: Optional[float] = None
    hrv_ms: Optional[float] = None
    readiness_score: Optional[float] = None
    weight_kg: Optional[float] = None
    bmi: Optional[float] = None
    waist_cm: Optional[float] = None
    body_fat_pct: Optional[float] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    grip_strength_kg: Optional[float] = None
    vo2_max: Optional[float] = None
    spo2_avg_pct: Optional[float] = None
    spo2_min_pct: Optional[float] = None
    respiratory_rate_rpm: Optional[float] = None
    pai_score: Optional[float] = None
    source: Optional[str] = None


_PRESSURE_FIELDS = ("systolic_bp", "diastolic_bp")
_PRESSURE_REFERENCE_PREFIX = "manual-bp:"


def _attach_metric_provenance(
    rows: List[Dict[str, Any]], quality_map: Dict[str, Dict[str, Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    enriched: List[Dict[str, Any]] = []
    for row in rows:
        copy_row = dict(row)
        day_quality = quality_map.get(str(copy_row.get("date_ref") or ""), {})
        copy_row["metric_provenance"] = {
            metric_key: {key: value for key, value in item.items() if key != "original_reference"}
            for metric_key, item in day_quality.items()
            if copy_row.get(metric_key) is not None
        }
        systolic, diastolic = (day_quality.get(key, {}) for key in _PRESSURE_FIELDS)
        reference = systolic.get("original_reference")
        copy_row["blood_pressure_paired"] = (
            isinstance(reference, str)
            and reference.startswith(_PRESSURE_REFERENCE_PREFIX)
            and reference == diastolic.get("original_reference")
            and systolic.get("method") == diastolic.get("method") == "manual_entry"
            and systolic.get("source") == diastolic.get("source")
            and all(copy_row.get(key) is not None for key in _PRESSURE_FIELDS)
        )
        enriched.append(copy_row)
    return enriched


@router.get("", response_model=List[Dict[str, Any]])
def get_metrics(
    days: Optional[int] = Query(None, ge=1),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
):
    if start_date is not None or end_date is not None:
        if start_date is None or end_date is None or days is not None:
            raise HTTPException(422, "Informe as duas datas do intervalo sem o parâmetro days.")
        if not 0 <= (end_date - start_date).days < 90:
            raise HTTPException(422, "O intervalo deve conter de 1 a 90 dias, em ordem cronológica.")
    db_path = get_db_path()
    try:
        repo = LongevityRepository(db_path)
        date_range = (
            (start_date.isoformat(), end_date.isoformat())
            if start_date is not None and end_date is not None else None
        )
        rows, quality_map = repo.get_daily_metrics_with_quality(days=days if days is not None else 3650, date_range=date_range)
        enriched = _attach_metric_provenance(rows, quality_map)
        if enriched:
            dates = [row["date_ref"] for row in enriched]
            sessions = repo.workout_days(min(dates), max(dates))
            for row in enriched:
                row["training_sessions"] = sessions.get(row["date_ref"], {"count": 0, "duration_min": 0})
        return enriched
    except FileNotFoundError:
        return []


@router.post("")
def add_or_update_metric(input_data: DailyMetricInput):
    try:
        selected_day = date.fromisoformat(input_data.date_ref)
        if selected_day.isoformat() != input_data.date_ref:
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Informe a data da medição no formato AAAA-MM-DD.") from None

    data = input_data.model_dump(exclude_unset=True)
    rhr_protocol = data.pop("rhr_protocol", None)
    if rhr_protocol and (input_data.rhr_bpm is None or not 20 <= input_data.rhr_bpm <= 250):
        raise HTTPException(422, "O protocolo em repouso acordado requer uma medição válida de FC.")
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    source = str(data.get("source") or "Manual").strip() or "Manual"
    data["source"] = source
    observed_at = datetime.now(timezone.utc).isoformat()
    method = "manual_entry" if source.lower() == "manual" else "api_upsert"
    if method == "manual_entry" and selected_day > profile_local_date(repo.get_user_profile())[0]:
        raise HTTPException(422, "A data da medição não pode ser posterior a hoje no fuso do perfil.")

    pressure_reference = None
    if method == "manual_entry" and all(data.get(key) is not None for key in _PRESSURE_FIELDS):
        pressure_reference = f"{_PRESSURE_REFERENCE_PREFIX}{uuid4()}"
    excluded_keys = {"date_ref", "source", "sleep_start", "sleep_end"}
    quality_items = [
        {
            "date_ref": input_data.date_ref,
            "metric_key": key,
            "source": source,
            "method": rhr_protocol if key == "rhr_bpm" and rhr_protocol else method,
            "observed_at": observed_at,
            "sample_count": 1,
            "coverage_pct": None,
            "quality_status": "high",
            "warnings": [],
            "original_reference": pressure_reference if key in _PRESSURE_FIELDS else None,
        }
        for key, value in data.items()
        if key not in excluded_keys and value is not None
    ]
    repo.upsert_daily_metric(data, quality_items=quality_items)
    return {"status": "ok", "message": f"Métrica para {input_data.date_ref} salva com sucesso"}


@router.get("/sync/status")
def get_sync_status(details: bool = False):
    status = dict(_zepp_sync_state)
    status["source_statuses"] = dict(_zepp_sync_state.get("source_statuses") or {})
    db_path = get_db_path()
    if db_path.is_file():
        saved = get_sync_snapshot(LongevityRepository(db_path), live_details=details)
        if status["is_syncing"]:
            saved.update({key: status[key] for key in ("is_syncing", "started_at", "current_source", "source_statuses")})
            saved["last_status"] = "running"
        return saved
    return status


@router.post("/sync/zepp")
def sync_zepp_data(days: Optional[int] = Query(None), full: bool = Query(False)):
    return _execute_sync(days=days, full=full, include_hevy=False)


@router.post("/sync/all")
def sync_all_sources(days: Optional[int] = Query(None), full: bool = Query(False)):
    return _execute_sync(days=days, full=full, include_hevy=True)


def _execute_sync(days: Optional[int] = None, full: bool = False, include_hevy: bool = True):
    db_path = get_db_path()
    origin = "http" if include_hevy else "http-zepp"
    if not _zepp_sync_lock.acquire(blocking=False):
        record_sync_contention(db_path, origin)
        append_sync_log(
            db_path,
            "WARNING",
            origin=origin,
            source="lock",
            event="lock_busy",
            status="lock_busy",
            message="Sincronização recusada (HTTP 409): outra sincronização HTTP já está em andamento no servidor.",
        )
        raise HTTPException(
            status_code=409,
            detail="Sincronização com a nuvem Zepp já está em andamento. Aguarde a conclusão da sincronização atual.",
        )

    try:
        from longevidade.sync_lock import file_sync_lock, read_sync_lock_owner, SyncLockTimeoutError

        lock_file = db_path.parent / "sync.lock"
        lock_owner = "http_sync" if include_hevy else "http_zepp"
        try:
            with file_sync_lock(lock_path=lock_file, timeout_seconds=0.1, owner=lock_owner):
                return _execute_sync_locked(days=days, full=full, include_hevy=include_hevy)
        except SyncLockTimeoutError:
            record_sync_contention(db_path, origin)
            holder = read_sync_lock_owner(lock_file)
            holder_note = f" ({holder['label']})" if holder and holder.get("label") else ""
            append_sync_log(
                db_path,
                "WARNING",
                origin=origin,
                source="lock",
                event="lock_busy",
                status="lock_busy",
                message=f"Sincronização recusada (HTTP 409): lock de arquivo ocupado{holder_note}.",
            )
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Outra operação de sincronização está em andamento no sistema operacional"
                    f"{holder_note} (lock de arquivo ocupado)."
                ),
            )
    finally:
        _zepp_sync_lock.release()


def _execute_sync_locked(days: Optional[int] = None, full: bool = False, include_hevy: bool = True):
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    with track_sync(repo, "http" if include_hevy else "http-zepp") as run:
        return _execute_sync_tracked(run, days, full, include_hevy)


def _execute_sync_tracked(run: SyncRun, days: int | None, full: bool, include_hevy: bool):
    started_monotonic = time.monotonic()
    origin = run.origin
    db_path = run.repo.db_path
    _zepp_sync_state["is_syncing"] = True
    _zepp_sync_state["started_at"] = datetime.now(timezone.utc).isoformat()
    _zepp_sync_state["last_status"] = "running"
    _zepp_sync_state["last_error"] = None
    _zepp_sync_state["source_statuses"] = {
        "zepp": "running",
        "google_health": "pending",
        "hevy": "pending" if include_hevy else "skipped",
    }
    _zepp_sync_state["current_source"] = "zepp"
    append_sync_log(
        db_path,
        "INFO",
        origin=origin,
        source="sync",
        event="sync_start",
        status="running",
        message=f"Iniciando sincronização manual (modo={'full' if full else 'incremental'}, days={days or 'auto'}, hevy={'sim' if include_hevy else 'não'}).",
    )
    try:
        repo = run.repo

        # 1. Importa dados do Zepp (Fonte primária de wearable)
        run.start("zepp")
        zepp_started = time.monotonic()
        zepp_result = import_zepp_data(ZEPP_DATA_DIR, repo, days=days, full=full)
        zepp_outcome = run.finish("zepp", zepp_result)
        zepp_elapsed = time.monotonic() - zepp_started

        # Não mascarar falha de coleta Zepp como sucesso nem reconciliar fontes
        # secundárias sobre snapshots sabidamente antigos.
        if zepp_outcome == "error":
            _set_sync_progress("zepp", zepp="error")
            exc_type = zepp_result.get("exception_type") if isinstance(zepp_result, dict) else None
            safe_diag = (
                zepp_result.get("exception_message")
                if isinstance(zepp_result, dict) and exc_type in {"ZeppCloudFetchError", "ZeppAuthError", "MISSING_CONFIGURATION"}
                else None
            )
            append_sync_log(
                db_path,
                "ERROR",
                origin=origin,
                source="zepp",
                event="source_failed",
                status="error",
                duration_s=zepp_elapsed,
                error_type=str(exc_type) if exc_type else "ZeppSyncError",
                message=f"Falha na sincronização Zepp: {safe_diag}" if safe_diag else "Falha na sincronização Zepp.",
            )
            detail = "Não foi possível atualizar os dados do Zepp."
            _zepp_sync_state["last_status"] = "error"
            _zepp_sync_state["last_error"] = detail
            raise HTTPException(status_code=502, detail=detail)
        append_sync_log(
            db_path,
            "INFO" if zepp_outcome in {"success", "no_new_data"} else "WARNING",
            origin=origin,
            source="zepp",
            event="source_done",
            status=zepp_outcome,
            duration_s=zepp_elapsed,
            message=(
                f"Zepp concluído: outcome={zepp_outcome}, "
                f"inseridos={zepp_result.get('records_inserted', 0) if isinstance(zepp_result, dict) else zepp_result}."
            ),
        )
        _set_sync_progress(
            "google_health",
            zepp=_sync_source_status(zepp_result),
            google_health="running",
        )

        # 2. Importa/Reconcilia dados da Google Health API / Health Connect (Passos, PA, Frequência Cardíaca, Peso, Gordura)
        from longevidade.ingestion.google_health_client import GoogleHealthClient
        from longevidade.ingestion.google_importer import sync_google_health_api

        run.start("google_health")
        gh_started = time.monotonic()
        gh_mode = "local"
        gh_reauth = False
        gh_err_type: str | None = None
        try:
            gh_client = GoogleHealthClient()
            gh_reauth = gh_client.is_reauthentication_required()
            if gh_client.is_authenticated() and not gh_reauth:
                gh_mode = "api_v4"
                google_result = sync_google_health_api(repo=repo, days=days or 90, client=gh_client)
            else:
                google_result = import_google_health_data(GOOGLE_DATA_DIR, repo)
        except Exception as exc:
            gh_err_type = type(exc).__name__
            google_result = {"status": "error", "records_inserted": 0}
        gh_outcome = run.finish("google_health", google_result)
        gh_elapsed = time.monotonic() - gh_started
        append_sync_log(
            db_path,
            "ERROR" if gh_outcome == "error" else ("WARNING" if gh_outcome == "partial" else "INFO"),
            origin=origin,
            source="google_health",
            event="source_failed" if gh_outcome == "error" else "source_done",
            status=gh_outcome,
            duration_s=gh_elapsed,
            error_type=gh_err_type,
            message=(
                f"Google Health ({gh_mode}) concluído: outcome={gh_outcome}, "
                f"inseridos={google_result.get('records_inserted', 0) if isinstance(google_result, dict) else 0}"
                f"{'; API v4 exige reautenticação' if gh_reauth and gh_mode == 'local' else ''}."
            ),
        )
        _set_sync_progress(
            "hevy" if include_hevy else "finalizing",
            google_health=_sync_source_status(google_result),
        )

        # 3. Importa treinos do Hevy (Musculação, volume e cargas)
        hevy_result = None
        hevy_count = 0
        if include_hevy:
            _set_sync_progress("hevy", hevy="running")
            run.start("hevy")
            hevy_started = time.monotonic()
            hevy_err_type: str | None = None
            try:
                from longevidade.ingestion.hevy_client import (
                    HevyClient,
                    HevyCredentials,
                    sync_hevy_workouts,
                )

                if HevyCredentials.get_api_key():
                    hevy_client = HevyClient()
                    hevy_result = sync_hevy_workouts(repo=repo, client=hevy_client, max_pages=100)
                    hevy_count = (
                        hevy_result.get("records_inserted", 0)
                        if isinstance(hevy_result, dict)
                        else 0
                    )
                else:
                    hevy_result = {
                        "status": "skipped",
                        "reason": "Chave da API do Hevy não configurada.",
                        "records_inserted": 0,
                    }
            except Exception as exc:
                hevy_err_type = type(exc).__name__
                hevy_result = {
                    "status": "error",
                    "records_inserted": 0,
                    "summary": "Não foi possível sincronizar o Hevy.",
                }
            _set_sync_progress("finalizing", hevy=_sync_source_status(hevy_result))
            hevy_outcome = run.finish("hevy", hevy_result)
            append_sync_log(
                db_path,
                "ERROR" if hevy_outcome == "error" else ("WARNING" if hevy_outcome == "partial" else "INFO"),
                origin=origin,
                source="hevy",
                event="source_failed" if hevy_outcome == "error" else "source_done",
                status=hevy_outcome,
                duration_s=time.monotonic() - hevy_started,
                error_type=hevy_err_type,
                message=f"Hevy concluído: outcome={hevy_outcome}, treinos={hevy_count}.",
            )

        zepp_count = (
            zepp_result.get("records_inserted", 0)
            if isinstance(zepp_result, dict)
            else (zepp_result if isinstance(zepp_result, int) else 0)
        )
        google_count = (
            google_result.get("records_inserted", 0)
            if isinstance(google_result, dict)
            else (google_result if isinstance(google_result, int) else 0)
        )

        try:
            repo.sync_latest_profile_weight()
        except Exception:
            logging.getLogger(__name__).warning("Não foi possível atualizar o peso do perfil após o sync.")

        try:
            from longevidade.calculators.kdm_age import recalculate_kdm_silently

            recalculate_kdm_silently(repo, logging.getLogger("backend.app.routers.metrics"))
        except Exception:
            logging.getLogger(__name__).warning("Não foi possível recalcular o KDM após o sync.")

        warnings = [
            f"A sincronização de {label} requer revisão."
            for source, label in (("zepp", "Zepp"), ("google_health", "Google Health"), ("hevy", "Hevy"))
            if run.outcomes.get(source) in {"partial", "error"}
        ]

        data_covered_until = zepp_result.get("data_covered_until") if isinstance(zepp_result, dict) else None
        if data_covered_until:
            try:
                datetime.fromisoformat(data_covered_until)
            except (TypeError, ValueError):
                data_covered_until = None

        _zepp_sync_state["last_sync"] = datetime.now(timezone.utc).isoformat()
        partial = run.outcome == "partial"
        _zepp_sync_state["last_status"] = "partial" if partial else "success"
        _zepp_sync_state["last_error"] = None

        try:
            repo.log_pipeline_run(
                source="SyncAll",
                records_inserted=zepp_count + google_count + hevy_count,
                status="AVISO" if partial else "SUCESSO",
                logs=f"Sincronização unificada: Zepp ({zepp_count}), Google ({google_count}), Hevy ({hevy_count})",
            )
        except Exception:
            logging.getLogger(__name__).warning("Não foi possível registrar o resumo do sync integrado.")

        append_sync_log(
            db_path,
            "WARNING" if partial else "INFO",
            origin=origin,
            source="sync",
            event="sync_done",
            status=run.outcome,
            duration_s=time.monotonic() - started_monotonic,
            message=(
                f"Sincronização manual concluída: outcome={run.outcome}, "
                f"Zepp={zepp_count}, Google={google_count}, Hevy={hevy_count}."
            ),
        )

        return {
            "status": {"partial": "partial", "not_configured": "disconnected"}.get(run.outcome, "ok"),
            "outcome": run.outcome,
            "zepp": _public_sync_result(zepp_result),
            "google_health": _public_sync_result(google_result),
            "hevy": _public_sync_result(hevy_result),
            "zepp_records_imported": zepp_count,
            "google_health_records_imported": google_count,
            "hevy_records_imported": hevy_count,
            "total_sources": 3,
            "warnings": warnings,
            "data_covered_until": data_covered_until,
        }
    except HTTPException as exc:
        _zepp_sync_state["last_status"] = "error"
        current_source = _zepp_sync_state.get("current_source")
        if current_source in {"zepp", "google_health", "hevy"}:
            _set_sync_progress(current_source, **{current_source: "error"})
        if not _zepp_sync_state.get("last_error"):
            _zepp_sync_state["last_error"] = str(exc.detail)
        append_sync_log(
            db_path,
            "ERROR",
            origin=origin,
            source=current_source or "sync",
            event="sync_failed",
            status="error",
            duration_s=time.monotonic() - started_monotonic,
            error_type=f"HTTP{exc.status_code}",
            message=f"Sincronização manual falhou na etapa {current_source or 'sync'}: {exc.detail}",
        )
        raise
    except Exception as exc:
        _zepp_sync_state["last_status"] = "error"
        current_source = _zepp_sync_state.get("current_source")
        if current_source in {"zepp", "google_health", "hevy"}:
            _set_sync_progress(current_source, **{current_source: "error"})
        _zepp_sync_state["last_error"] = 'Falha na sincronização integrada.'
        append_sync_log(
            db_path,
            "ERROR",
            origin=origin,
            source=current_source or "sync",
            event="sync_exception",
            status="error",
            duration_s=time.monotonic() - started_monotonic,
            error_type=type(exc).__name__,
            message=f"Exceção inesperada durante sincronização manual na etapa {current_source or 'sync'}.",
        )
        raise
    finally:
        _zepp_sync_state["is_syncing"] = False
        _zepp_sync_state["current_source"] = None


def _public_sync_result(result):
    if not isinstance(result, dict):
        return result
    counts = {
        key: result[key]
        for key in ("records_inserted", "records_read", "records_rejected", "records_skipped", "records_updated")
        if isinstance(result.get(key), int)
    }
    outcome = sync_outcome(result)
    status = {
        "error": "error", "partial": "partial", "not_configured": "skipped",
        "success": "SUCESSO", "no_new_data": "SUCESSO",
    }[outcome]
    return {**counts, "status": status, "outcome": outcome}

