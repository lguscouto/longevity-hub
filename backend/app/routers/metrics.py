import threading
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
    if not isinstance(result, dict):
        return "completed"
    status = str(result.get("status", "")).strip().lower()
    if status in {"erro", "error"}:
        return "error"
    if status in {"aviso", "warning", "partial"}:
        return "partial"
    if status == "skipped":
        return "skipped"
    return "completed"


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
        return _attach_metric_provenance(rows, quality_map)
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
def get_sync_status():
    status = dict(_zepp_sync_state)
    status["source_statuses"] = dict(_zepp_sync_state.get("source_statuses") or {})
    if not status.get("last_sync"):
        try:
            db_path = get_db_path()
            if db_path.exists():
                repo = LongevityRepository(db_path)
                runs = repo.get_pipeline_runs(limit=1)
                if runs:
                    status["last_sync"] = runs[0].get("run_at")
                    status["last_status"] = (
                        "success"
                        if runs[0].get("status") in ("SUCESSO", "ok")
                        else "partial"
                    )
        except Exception:
            pass
    return status


@router.post("/sync/zepp")
def sync_zepp_data(days: Optional[int] = Query(None), full: bool = Query(False)):
    return _execute_sync(days=days, full=full, include_hevy=False)


@router.post("/sync/all")
def sync_all_sources(days: Optional[int] = Query(None), full: bool = Query(False)):
    return _execute_sync(days=days, full=full, include_hevy=True)


def _execute_sync(days: Optional[int] = None, full: bool = False, include_hevy: bool = True):
    if not _zepp_sync_lock.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="Sincronização com a nuvem Zepp já está em andamento. Aguarde a conclusão da sincronização atual.",
        )

    try:
        from longevidade.sync_lock import file_sync_lock, SyncLockTimeoutError

        lock_file = get_db_path().parent / "sync.lock"
        try:
            with file_sync_lock(lock_path=lock_file, timeout_seconds=0.1):
                return _execute_sync_locked(days=days, full=full, include_hevy=include_hevy)
        except SyncLockTimeoutError:
            raise HTTPException(
                status_code=409,
                detail="Outra operação de sincronização está em andamento no sistema operacional (lock de arquivo ocupado).",
            )
    finally:
        _zepp_sync_lock.release()


def _execute_sync_locked(days: Optional[int] = None, full: bool = False, include_hevy: bool = True):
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
    try:
        db_path = get_db_path()
        initialize_db(db_path)
        repo = LongevityRepository(db_path)

        # 1. Importa dados do Zepp (Fonte primária de wearable)
        zepp_result = import_zepp_data(ZEPP_DATA_DIR, repo, days=days, full=full)

        # Não mascarar falha de coleta Zepp como sucesso nem reconciliar fontes
        # secundárias sobre snapshots sabidamente antigos.
        if isinstance(zepp_result, dict) and zepp_result.get("status") == "ERRO":
            _set_sync_progress("zepp", zepp="error")
            detail = "Não foi possível atualizar os dados do Zepp."
            _zepp_sync_state["last_status"] = "error"
            _zepp_sync_state["last_error"] = detail
            raise HTTPException(status_code=502, detail=detail)
        _set_sync_progress(
            "google_health",
            zepp=_sync_source_status(zepp_result),
            google_health="running",
        )

        # 2. Importa/Reconcilia dados da Google Health API / Health Connect (Passos, PA, Frequência Cardíaca, Peso, Gordura)
        from longevidade.ingestion.google_health_client import GoogleHealthClient
        from longevidade.ingestion.google_importer import sync_google_health_api

        gh_client = GoogleHealthClient()
        if gh_client.is_authenticated() and not gh_client.is_reauthentication_required():
            google_result = sync_google_health_api(repo=repo, days=days or 90, client=gh_client)
        else:
            google_result = import_google_health_data(GOOGLE_DATA_DIR, repo)
        _set_sync_progress(
            "hevy" if include_hevy else "finalizing",
            google_health=_sync_source_status(google_result),
        )

        # 3. Importa treinos do Hevy (Musculação, volume e cargas)
        hevy_result = None
        hevy_count = 0
        if include_hevy:
            _set_sync_progress("hevy", hevy="running")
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
            except Exception:
                hevy_result = {
                    "status": "error",
                    "records_inserted": 0,
                    "summary": "Não foi possível sincronizar o Hevy.",
                }
            _set_sync_progress("finalizing", hevy=_sync_source_status(hevy_result))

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
            pass

        try:
            import logging
            from longevidade.calculators.kdm_age import recalculate_kdm_silently

            recalculate_kdm_silently(repo, logging.getLogger("backend.app.routers.metrics"))
        except Exception:
            pass

        warnings = []
        if isinstance(zepp_result, dict) and zepp_result.get("warnings"):
            warnings.extend(zepp_result["warnings"])
        if isinstance(google_result, dict) and google_result.get("warnings"):
            warnings.extend(google_result["warnings"])
        if isinstance(hevy_result, dict) and hevy_result.get("warnings"):
            warnings.extend(hevy_result["warnings"])

        data_covered_until = None
        if isinstance(zepp_result, dict) and zepp_result.get("data_covered_until"):
            data_covered_until = zepp_result["data_covered_until"]

        _zepp_sync_state["last_sync"] = datetime.now(timezone.utc).isoformat()
        partial = any(isinstance(result, dict) and str(result.get('status', '')).lower() in ('erro', 'error', 'aviso', 'partial') for result in (google_result, hevy_result)) or bool(warnings)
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
            pass

        return {
            "status": "partial" if partial else "ok",
            "zepp": zepp_result,
            "google_health": google_result,
            "hevy": hevy_result,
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
        raise
    except Exception:
        _zepp_sync_state["last_status"] = "error"
        current_source = _zepp_sync_state.get("current_source")
        if current_source in {"zepp", "google_health", "hevy"}:
            _set_sync_progress(current_source, **{current_source: "error"})
        _zepp_sync_state["last_error"] = 'Falha na sincronização integrada.'
        raise
    finally:
        _zepp_sync_state["is_syncing"] = False
        _zepp_sync_state["current_source"] = None

