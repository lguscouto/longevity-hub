import json
import hashlib
from datetime import date
from longevidade.exercises.matcher import TARGET_MUSCLES_PT
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from backend.app.config import get_db_path, ZEPP_DATA_DIR
from longevidade.db.repository import LongevityRepository
from longevidade.db.schema import initialize_db
from longevidade.ingestion.hevy_client import (
    HevyClient,
    HevyCredentials,
    sync_hevy_workouts,
)
from longevidade.ingestion.zepp_importer import parse_zepp_workouts
from longevidade.ingestion.zepp_workout_decoder import (
    _zepp_summary_number as _zepp_number,
    decode_zepp_heart_zones,
    decode_zepp_strength_workout,
    summarize_zepp_workout_detail as _zepp_workout_summary,
    summarize_zepp_workout_list as _zepp_list_summary,
)

router = APIRouter(prefix="/api/workouts", tags=["Workouts"])


def _workout_detail_owner(request: Request) -> bool:
    from backend.app.access import OWNER_COOKIE, _local_owner_request, owner_authenticated
    return owner_authenticated(request.cookies.get(OWNER_COOKIE), allow_local=_local_owner_request(request))


class HevyCredentialsInput(BaseModel):
    api_key: str


class HevySyncRequest(BaseModel):
    max_pages: Optional[int] = 100


@router.get("", response_model=List[Dict[str, Any]])
def get_workouts(
    limit: int = Query(500, ge=1, le=2000),
    category: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    days: Optional[int] = Query(None),
):
    """Retorna lista de treinos individuais com filtros por fonte (Hevy/Zepp), categoria, busca textual e lazy-load."""
    db_path = get_db_path()
    try:
        initialize_db(db_path)
        repo = LongevityRepository(db_path)

        # Lazy-load fallback: se a tabela de treinos estiver vazia mas workout_history.json existir no disco
        if repo.count_workouts() == 0 and ZEPP_DATA_DIR.exists() and (ZEPP_DATA_DIR / "workout_history.json").is_file():
            parsed = parse_zepp_workouts(ZEPP_DATA_DIR)
            if parsed:
                repo.upsert_workouts(parsed)

        if days is not None and days > 0 and not start_date:
            from datetime import date, timedelta
            start_date = (date.today() - timedelta(days=days)).isoformat()

        workouts = repo.get_workouts(
            limit=limit,
            category=category,
            start_date=start_date,
            end_date=end_date,
            source=source,
            search=search,
        )
        for workout in workouts:
            # Raw Zepp workout details can include exact GPS coordinates.
            raw_json = workout.pop("raw_json", None)
            if workout.get("source") == "Zepp" and isinstance(raw_json, str) and raw_json:
                try:
                    summary = _zepp_list_summary(json.loads(raw_json))
                except (TypeError, ValueError):
                    summary = {}
                if summary:
                    workout["zepp_summary"] = summary
        return workouts
    except FileNotFoundError:
        return []


@router.get("/summary")
def get_workouts_summary(
    days: Optional[int] = Query(None),
    source: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
) -> Dict[str, Any]:
    """Retorna os KPIs agregados de treinos (volume total em kg, sessões, calorias, duração e FC média)."""
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    return repo.get_workouts_summary(
        days=days,
        source=source,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/hevy/status")
def get_hevy_status() -> Dict[str, Any]:
    """Retorna o status da conexão da API Hevy e informações do perfil autenticado."""
    client = HevyClient()
    key = client.api_key
    has_key = client.is_configured()

    masked_key = None
    if has_key and key:
        masked_key = f"{key[:6]}...{key[-4:]}" if len(key) > 10 else "***"

    if not has_key:
        return {
            "connected": False,
            "has_api_key": False,
            "masked_api_key": None,
            "user": None,
            "error": "Chave da API do Hevy não configurada.",
        }

    user_info, err = client.get_user_info()
    if err:
        return {
            "connected": False,
            "has_api_key": True,
            "masked_api_key": masked_key,
            "user": None,
            "error": err,
        }

    user_data = user_info.get("data") if isinstance(user_info, dict) else None
    return {
        "connected": True,
        "has_api_key": True,
        "masked_api_key": masked_key,
        "user": user_data,
        "error": None,
    }


@router.post("/hevy/credentials")
def save_hevy_credentials(data: HevyCredentialsInput) -> Dict[str, Any]:
    """Salva a chave de API do Hevy e testa a conexão imediatamente."""
    clean_key = data.api_key.strip()
    if not clean_key:
        raise HTTPException(status_code=400, detail="A chave de API não pode estar vazia.")

    # Testa chave diretamente
    test_client = HevyClient(api_key=clean_key)
    user_info, err = test_client.get_user_info()
    if err:
        raise HTTPException(status_code=400, detail=f"Chave da API inválida ou erro no Hevy: {err}")

    # Salva no cofre
    HevyCredentials.save_api_key(clean_key)
    masked_key = f"{clean_key[:6]}...{clean_key[-4:]}" if len(clean_key) > 10 else "***"

    return {
        "status": "ok",
        "message": "Chave da API do Hevy validada e salva com sucesso.",
        "masked_api_key": masked_key,
        "user": user_info.get("data") if isinstance(user_info, dict) else None,
    }


class ExerciseLinkInput(BaseModel):
    exercise_title: str
    catalog_id: str


@router.post("/hevy/sync")
def sync_hevy(req: HevySyncRequest = HevySyncRequest()) -> Dict[str, Any]:
    """Dispara a sincronização de treinos do Hevy para o repositório SQLite."""
    db_path = get_db_path()
    client = HevyClient()

    from longevidade.sync_lock import file_sync_lock, read_sync_lock_owner, SyncLockTimeoutError
    from longevidade.sync_logging import append_sync_log
    from longevidade.sync_status import record_sync_contention, track_sync
    import time

    lock_file = db_path.parent / "sync.lock"
    started = time.monotonic()
    try:
        with file_sync_lock(lock_path=lock_file, timeout_seconds=0.1, owner="http_hevy"):
            initialize_db(db_path)
            repo = LongevityRepository(db_path)
            with track_sync(repo, "http-hevy") as run:
                run.start("hevy")
                result = sync_hevy_workouts(repo=repo, client=client, max_pages=req.max_pages or 100)
                outcome = run.finish("hevy", result)
                result = {**result, "outcome": outcome}
            append_sync_log(
                db_path,
                "ERROR" if outcome == "error" else ("WARNING" if outcome == "partial" else "INFO"),
                origin="http-hevy",
                source="hevy",
                event="source_failed" if outcome == "error" else "source_done",
                status=outcome,
                duration_s=time.monotonic() - started,
                message=f"Sincronização manual Hevy finalizada: outcome={outcome}, inseridos={result.get('records_inserted', 0)}.",
            )
            return result
    except SyncLockTimeoutError:
        record_sync_contention(db_path, "http-hevy")
        holder = read_sync_lock_owner(lock_file)
        holder_note = f" ({holder['label']})" if holder and holder.get("label") else ""
        append_sync_log(
            db_path,
            "WARNING",
            origin="http-hevy",
            source="lock",
            event="lock_busy",
            status="lock_busy",
            message=f"Sincronização Hevy recusada (HTTP 409): lock ocupado{holder_note}.",
        )
        raise HTTPException(
            status_code=409,
            detail=f"Outra operação de sincronização está em andamento no sistema operacional{holder_note} (lock de arquivo ocupado).",
        )


@router.get("/catalog", response_model=Dict[str, Any])
def get_exercise_catalog(
    query: Optional[str] = Query(None),
    muscle_group: Optional[str] = Query(None),
    equipment: Optional[str] = Query(None),
    body_part: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    """Retorna itens paginados do catálogo de exercícios físicos com filtros."""
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    return repo.get_exercise_catalog(
        query=query,
        muscle_group=muscle_group,
        equipment=equipment,
        body_part=body_part,
        limit=limit,
        offset=offset,
    )


@router.get("/catalog/{catalog_id}", response_model=Dict[str, Any])
def get_catalog_exercise_detail(catalog_id: str) -> Dict[str, Any]:
    """Retorna os detalhes completos de um exercício do catálogo por ID."""
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)
    item = repo.get_exercise_catalog_by_id(catalog_id)
    if not item:
        raise HTTPException(status_code=404, detail="Exercício não encontrado no catálogo.")
    return item


@router.post("/exercises/link")
def link_exercise_to_catalog(data: ExerciseLinkInput) -> Dict[str, Any]:
    """Vincula manualmente um título de exercício do treino a um item do catálogo."""
    title = data.exercise_title.strip()
    catalog_id = data.catalog_id.strip()
    if not title:
        raise HTTPException(status_code=400, detail="O título do exercício não pode estar vazio.")
    if not catalog_id:
        raise HTTPException(status_code=400, detail="O ID do catálogo não pode estar vazio.")

    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)

    cat_item = repo.get_exercise_catalog_by_id(catalog_id)
    if not cat_item:
        raise HTTPException(status_code=404, detail="Exercício de catálogo informado não existe.")

    repo.set_exercise_mapping(title, catalog_id, is_manual=1, confidence=1.0)
    return {
        "status": "ok",
        "message": f"Exercício '{title}' vinculado com sucesso ao item #{catalog_id} ({cat_item['name']}).",
        "linked_exercise": cat_item,
    }


@router.get("/athlete")
def athlete_sessions(start_date: date, end_date: date, request: Request) -> list[dict[str, Any]]:
    if not _workout_detail_owner(request):
        raise HTTPException(403, "Acesso restrito ao proprietário.")
    if not 0 <= (end_date - start_date).days < 366:
        raise HTTPException(422, "Informe um intervalo de até 366 dias.")
    sessions = LongevityRepository(get_db_path()).athlete_sessions(start_date.isoformat(), end_date.isoformat())
    for session in sessions:
        for exercise in session["exercises"]:
            exercise["muscle"] = TARGET_MUSCLES_PT.get(exercise["target"])
        raw = session.pop("raw_json")
        if session["source"] == "Zepp" and raw:
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            if isinstance(payload, dict):
                session["zepp_heart_zones"] = decode_zepp_heart_zones(payload.get("heart_range"))
    return sessions


@router.get("/{workout_id}")
def get_workout_details(workout_id: str, request: Request) -> Dict[str, Any]:
    """Retorna os detalhes completos de uma sessão de treino incluindo exercícios e séries estruturados."""
    db_path = get_db_path()
    initialize_db(db_path)
    repo = LongevityRepository(db_path)

    workout = repo.get_workout_details(workout_id)
    if not workout:
        raise HTTPException(status_code=404, detail="Sessão de treino não encontrada.")
    is_owner = _workout_detail_owner(request)
    if workout.get("source") == "Zepp" and workout.get("raw_json") and is_owner:
        raw_workout: Any = None
        try:
            raw_workout = json.loads(workout["raw_json"])
            workout["zepp_detail"] = raw_workout.get("detail") if isinstance(raw_workout, dict) else None
            workout["zepp_summary"] = _zepp_workout_summary(raw_workout)
            if "aerobic_training_effect" not in workout["zepp_summary"]:
                te_db = _zepp_number(workout, "training_effect", allow_zero=False)
                if te_db is not None:
                    workout["zepp_summary"]["aerobic_training_effect"] = round(te_db / 10.0, 1)
            workout["zepp_heart_zones"] = (
                decode_zepp_heart_zones(raw_workout.get("heart_range"))
                if isinstance(raw_workout, dict)
                else None
            )
        except (TypeError, ValueError):
            raw_workout = None
            workout["zepp_detail"] = None
            workout["zepp_summary"] = {}
            workout["zepp_heart_zones"] = None
        event_id = hashlib.sha256(f"workout_detail|{workout_id}".encode("utf-8")).hexdigest()
        event = repo.get_zepp_event_by_id(event_id)
        if event:
            try:
                normalized = json.loads(event.get("normalized_json") or "{}")
                workout["zepp_detail_status"] = normalized.get("status")
                workout["zepp_detail_decoded"] = normalized.get("decoded")
            except (TypeError, ValueError, AttributeError):
                workout["zepp_detail_decoded"] = None
        workout["zepp_strength"] = decode_zepp_strength_workout(
            raw_workout, workout.get("zepp_detail_decoded"), data_dir=ZEPP_DATA_DIR
        )
    else:
        workout.pop("zepp_detail", None)
        workout.pop("zepp_summary", None)
        workout.pop("zepp_detail_status", None)
        workout.pop("zepp_detail_decoded", None)
        workout.pop("zepp_heart_zones", None)
        workout.pop("zepp_strength", None)
    workout.pop("raw_json", None)
    return workout

