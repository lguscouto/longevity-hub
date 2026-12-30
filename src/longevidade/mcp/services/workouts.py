"""Serviços MCP para treinos (Hevy/Zepp), sessões do atleta e catálogo de exercícios."""

from __future__ import annotations

from datetime import timedelta
import hashlib
import json
from typing import Any

from longevidade.exercises.matcher import TARGET_MUSCLES_PT
from longevidade.ingestion.zepp_workout_decoder import (
    _zepp_summary_number,
    decode_zepp_heart_zones,
    decode_zepp_strength_workout,
    summarize_zepp_workout_detail,
    summarize_zepp_workout_list,
)
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import profile_local_date


def _strip_gps_fields(decoded: Any) -> Any:
    """Remove coordenadas GPS brutas preservando curvas fisiológicas, voltas e força."""
    if not isinstance(decoded, dict):
        return decoded
    sanitized = dict(decoded)
    if "route" in sanitized:
        route_val = sanitized.pop("route")
        sanitized["route_points_count"] = len(route_val) if isinstance(route_val, list) else 0
    return sanitized


def get_workouts(
    config: McpRuntimeConfig,
    *,
    limit: int = 100,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    days: int | None = None,
    source: str | None = None,
    search: str | None = None,
    include_summary: bool = True,
) -> dict[str, Any]:
    """Lista sessões de treino (política Hevy=força / Zepp=cardio) e KPIs agregados."""
    if not 1 <= limit <= 2000:
        raise McpDomainError("limit deve estar entre 1 e 2000.")
    if days is not None and not 1 <= days <= 3650:
        raise McpDomainError("days deve estar entre 1 e 3650.")
    resolved_start = parse_iso_date(start_date, "start_date").isoformat() if start_date else None
    resolved_end = parse_iso_date(end_date, "end_date").isoformat() if end_date else None
    if resolved_start and resolved_end and resolved_start > resolved_end:
        raise McpDomainError("start_date deve ser anterior ou igual a end_date.")

    if not config.db_path.is_file():
        return {"count": 0, "items": [], "summary": None}

    repo = get_repository(config)
    if days is not None and not resolved_start:
        local_today, _ = profile_local_date(repo.get_user_profile())
        resolved_start = (local_today - timedelta(days=days)).isoformat()

    workouts = repo.get_workouts(
        limit=limit,
        category=category,
        start_date=resolved_start,
        end_date=resolved_end,
        source=source,
        search=search,
    )
    for workout in workouts:
        raw_json = workout.pop("raw_json", None)
        if workout.get("source") == "Zepp" and isinstance(raw_json, str) and raw_json:
            try:
                summary = summarize_zepp_workout_list(json.loads(raw_json))
            except (TypeError, ValueError):
                summary = {}
            if summary:
                workout["zepp_summary"] = summary

    summary_payload = (
        repo.get_workouts_summary(
            days=days,
            source=source,
            start_date=resolved_start,
            end_date=resolved_end,
        )
        if include_summary
        else None
    )
    return sanitize_json_value({
        "count": len(workouts),
        "modality_policy": "Força pelo Hevy; corrida, caminhada e cardio pelo Zepp.",
        "summary": summary_payload,
        "items": workouts,
    })


def get_workout_details(
    config: McpRuntimeConfig,
    *,
    workout_id: str,
) -> dict[str, Any]:
    """Retorna detalhe completo de uma sessão com séries, zonas FC e decodificação sem GPS."""
    clean_id = (workout_id or "").strip()
    if not clean_id:
        raise McpDomainError("workout_id é obrigatório.")
    if not config.db_path.is_file():
        raise McpDomainError("Banco de dados do Longevidade Hub não encontrado.")

    repo = get_repository(config)
    workout = repo.get_workout_details(clean_id)
    if not workout:
        raise McpDomainError(f"Sessão de treino '{clean_id}' não encontrada.")

    if workout.get("source") == "Zepp" and workout.get("raw_json"):
        raw_workout: Any = None
        try:
            raw_workout = json.loads(workout["raw_json"])
            workout["zepp_summary"] = summarize_zepp_workout_detail(raw_workout)
            if "aerobic_training_effect" not in workout["zepp_summary"]:
                te_db = _zepp_summary_number(workout, "training_effect", allow_zero=False)
                if te_db is not None:
                    workout["zepp_summary"]["aerobic_training_effect"] = round(te_db / 10.0, 1)
            workout["zepp_heart_zones"] = (
                decode_zepp_heart_zones(raw_workout.get("heart_range"))
                if isinstance(raw_workout, dict)
                else None
            )
        except (TypeError, ValueError):
            raw_workout = None
            workout["zepp_summary"] = {}
            workout["zepp_heart_zones"] = None

        event_id = hashlib.sha256(f"workout_detail|{clean_id}".encode("utf-8")).hexdigest()
        event = repo.get_zepp_event_by_id(event_id)
        decoded_for_strength = None
        if event:
            try:
                normalized = json.loads(event.get("normalized_json") or "{}")
                workout["zepp_detail_status"] = normalized.get("status")
                decoded_for_strength = normalized.get("decoded")
                workout["zepp_detail_decoded"] = _strip_gps_fields(decoded_for_strength)
            except (TypeError, ValueError, AttributeError):
                workout["zepp_detail_decoded"] = None
        workout["zepp_strength"] = decode_zepp_strength_workout(
            raw_workout, decoded_for_strength, data_dir=config.zepp_data_dir
        )

    workout.pop("raw_json", None)
    return sanitize_json_value(workout)


def get_athlete_sessions(
    config: McpRuntimeConfig,
    *,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Retorna sessões do atleta (Neofuturista) com músculos mapeados e zonas FC (até 366 dias)."""
    start = parse_iso_date(start_date, "start_date")
    end = parse_iso_date(end_date, "end_date")
    if not 0 <= (end - start).days < 366:
        raise McpDomainError("Informe um intervalo cronológico de 1 a 366 dias.")
    if not config.db_path.is_file():
        return {"count": 0, "start_date": start.isoformat(), "end_date": end.isoformat(), "sessions": []}

    repo = get_repository(config)
    sessions = repo.athlete_sessions(start.isoformat(), end.isoformat())
    for session in sessions:
        for exercise in session.get("exercises", []):
            exercise["muscle"] = TARGET_MUSCLES_PT.get(exercise.get("target"))
        raw = session.pop("raw_json", None)
        if session.get("source") == "Zepp" and raw:
            try:
                payload = json.loads(raw)
            except ValueError:
                continue
            if isinstance(payload, dict):
                session["zepp_heart_zones"] = decode_zepp_heart_zones(payload.get("heart_range"))
    return sanitize_json_value({
        "count": len(sessions),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "sessions": sessions,
    })


def search_exercise_catalog(
    config: McpRuntimeConfig,
    *,
    query: str | None = None,
    muscle_group: str | None = None,
    equipment: str | None = None,
    body_part: str | None = None,
    catalog_id: str | None = None,
    include_mappings: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Busca no catálogo de 1.300+ exercícios, detalhe por ID ou mapeamentos ativos."""
    if not 1 <= limit <= 200:
        raise McpDomainError("limit deve estar entre 1 e 200.")
    if offset < 0:
        raise McpDomainError("offset deve ser >= 0.")
    if not config.db_path.is_file():
        return {"items": [], "total": 0}

    repo = get_repository(config)
    if catalog_id:
        item = repo.get_exercise_catalog_by_id(catalog_id.strip())
        if not item:
            raise McpDomainError(f"Exercício de catálogo '{catalog_id}' não encontrado.")
        result: dict[str, Any] = {"item": item}
    else:
        result = repo.get_exercise_catalog(
            query=query,
            muscle_group=muscle_group,
            equipment=equipment,
            body_part=body_part,
            limit=limit,
            offset=offset,
        )

    if include_mappings:
        result["exercise_mappings"] = repo.get_exercise_mappings()
    return sanitize_json_value(result)
