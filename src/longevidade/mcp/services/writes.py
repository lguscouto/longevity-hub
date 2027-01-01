"""Serviços MCP de escrita operacional segura (bloqueados em modo --read-only)."""

from __future__ import annotations

from typing import Any

from longevidade.context.models import HealthEventCreate
from longevidade.context.service import get_timeline_service
from longevidade.db.repository import RoutinePauseConflict
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.mcp.settings import load_mcp_settings
from longevidade.metrics.dashboard_service import profile_local_date


def _require_writable(config: McpRuntimeConfig) -> None:
    persisted = load_mcp_settings(config.data_dir)
    if not persisted.enabled:
        raise McpDomainError(
            "O servidor MCP está desligado no Longevidade Hub (Perfil → Integrações). Ative-o para retomar o acesso."
        )
    if config.read_only or persisted.read_only:
        raise McpDomainError(
            "O servidor MCP está em modo somente leitura (--read-only). Operações de escrita estão desabilitadas."
        )
    if not config.db_path.is_file():
        raise McpDomainError(
            "Banco de dados do Longevidade Hub ainda não foi inicializado."
        )


def _validate_scale_1_5(name: str, value: int | None) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        raise McpDomainError(f"O campo '{name}' deve ser um inteiro entre 1 e 5.")


def _validate_binary_flag(name: str, value: int | None) -> None:
    if value is None:
        return
    if isinstance(value, bool) or value not in (0, 1):
        raise McpDomainError(f"O campo '{name}' deve ser 0 ou 1.")


def upsert_daily_checkin(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
    energy_score: int | None = None,
    readiness_self_score: int | None = None,
    perceived_sleep_quality: int | None = None,
    mood_score: int | None = None,
    perceived_stress: int | None = None,
    soreness_score: int | None = None,
    pain_score: int | None = None,
    symptom_severity: int | None = None,
    illness: int | None = None,
    alcohol_units: float | None = None,
    caffeine_last_at: str | None = None,
    bedtime_target_met: int | None = None,
    notes: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Grava ou atualiza o check-in diário preservando campos não informados."""
    _require_writable(config)
    repo = get_repository(config)
    local_today, _ = profile_local_date(repo.get_user_profile())
    target_date = parse_iso_date(date_ref, "date_ref") if date_ref else local_today
    if target_date > local_today:
        raise McpDomainError("A data do check-in não pode estar no futuro no fuso do perfil.")

    for field_name, val in (
        ("energy_score", energy_score),
        ("readiness_self_score", readiness_self_score),
        ("perceived_sleep_quality", perceived_sleep_quality),
        ("mood_score", mood_score),
        ("perceived_stress", perceived_stress),
        ("soreness_score", soreness_score),
        ("pain_score", pain_score),
        ("symptom_severity", symptom_severity),
    ):
        _validate_scale_1_5(field_name, val)

    _validate_binary_flag("illness", illness)
    _validate_binary_flag("bedtime_target_met", bedtime_target_met)
    if alcohol_units is not None and (isinstance(alcohol_units, bool) or alcohol_units < 0):
        raise McpDomainError("alcohol_units deve ser >= 0.")

    existing = repo.get_daily_checkin(target_date.isoformat()) or {}
    provided: set[str] = {"date_ref"}
    candidate_fields = {
        "energy_score": energy_score,
        "readiness_self_score": readiness_self_score,
        "perceived_sleep_quality": perceived_sleep_quality,
        "mood_score": mood_score,
        "perceived_stress": perceived_stress,
        "soreness_score": soreness_score,
        "pain_score": pain_score,
        "symptom_severity": symptom_severity,
        "illness": illness,
        "alcohol_units": alcohol_units,
        "caffeine_last_at": caffeine_last_at,
        "bedtime_target_met": bedtime_target_met,
        "notes": notes,
        "tags": tags,
    }
    payload: dict[str, Any] = {
        "date_ref": target_date.isoformat(),
        "energy_score": existing.get("energy_score"),
        "readiness_self_score": existing.get("readiness_self_score"),
        "perceived_sleep_quality": existing.get("perceived_sleep_quality"),
        "mood_score": existing.get("mood_score"),
        "perceived_stress": existing.get("perceived_stress"),
        "soreness_score": existing.get("soreness_score"),
        "pain_score": existing.get("pain_score"),
        "symptom_severity": existing.get("symptom_severity"),
        "illness": existing.get("illness", 0),
        "alcohol_units": existing.get("alcohol_units", 0.0),
        "caffeine_last_at": existing.get("caffeine_last_at"),
        "bedtime_target_met": existing.get("bedtime_target_met"),
        "notes": existing.get("notes"),
        "tags": existing.get("tags", []),
    }
    for key, val in candidate_fields.items():
        if val is not None:
            payload[key] = val
            provided.add(key)

    payload["_provided_fields"] = provided
    repo.upsert_daily_checkin(payload)
    saved = repo.get_daily_checkin(target_date.isoformat())
    return sanitize_json_value({
        "status": "ok",
        "date_ref": target_date.isoformat(),
        "checkin": saved,
    })


def toggle_supplement_log(
    config: McpRuntimeConfig,
    *,
    supplement_id: int,
    date_ref: str | None = None,
) -> dict[str, Any]:
    """Alterna o registro de tomada diária de um suplemento, respeitando pausas de rotina."""
    _require_writable(config)
    repo = get_repository(config)
    local_today, _ = profile_local_date(repo.get_user_profile())
    target_date = parse_iso_date(date_ref, "date_ref") if date_ref else local_today

    all_supplements = repo.get_supplements(only_active=False)
    matched = next((item for item in all_supplements if item.get("id") == supplement_id), None)
    if matched is None:
        raise McpDomainError(f"Suplemento #{supplement_id} não encontrado.")

    try:
        repo.toggle_supplement_log(supplement_id, target_date.isoformat())
    except RoutinePauseConflict as exc:
        raise McpDomainError(str(exc)) from exc

    taken_ids = repo.get_supplement_logs_for_date(target_date.isoformat())
    return sanitize_json_value({
        "status": "ok",
        "supplement_id": supplement_id,
        "supplement_name": matched.get("name"),
        "date_ref": target_date.isoformat(),
        "taken": supplement_id in taken_ids,
        "taken_ids_for_date": taken_ids,
    })


def create_timeline_event(
    config: McpRuntimeConfig,
    *,
    date_ref: str,
    event_type: str,
    category: str,
    title: str,
    description: str | None = None,
    significance: str = "normal",
    is_pinned: bool = False,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Cria um evento manual na Linha do Tempo com as mesmas validações da API REST."""
    _require_writable(config)
    parsed_date = parse_iso_date(date_ref, "date_ref").isoformat()
    meta = dict(metadata or {})

    if meta.get("checkin_event"):
        severity = meta.get("severity")
        if isinstance(severity, bool) or not isinstance(severity, int) or not 1 <= severity <= 5:
            raise McpDomainError("A intensidade (metadata.severity) deve estar entre 1 e 5.")
        intervention_id = meta.get("intervention_id")
        if intervention_id is not None:
            if isinstance(intervention_id, bool) or not isinstance(intervention_id, int):
                raise McpDomainError("metadata.intervention_id inválido.")
            interventions = get_repository(config).get_interventions()
            if not any(item.get("id") == intervention_id for item in interventions):
                raise McpDomainError("Intervenção referenciada em metadata.intervention_id não encontrada.")

    try:
        payload = HealthEventCreate(
            date_ref=parsed_date,
            event_type=event_type.strip(),
            category=category.strip(),
            title=title.strip(),
            description=description,
            significance=significance,
            is_pinned=is_pinned,
            metadata=meta,
        )
    except Exception as exc:
        raise McpDomainError(f"Dados inválidos para evento da timeline: {exc}") from exc

    created = get_timeline_service(config.db_path).create_manual_event(payload)
    return sanitize_json_value({
        "status": "ok",
        "event": created,
    })


def save_daily_compliance(
    config: McpRuntimeConfig,
    *,
    sleep_schedule_ok: bool,
    supplements_ok: bool,
    exercise_ok: bool,
    fasting_window_ok: bool,
    date_ref: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Registra a conformidade diária dos 4 pilares do protocolo."""
    _require_writable(config)
    repo = get_repository(config)
    local_today, _ = profile_local_date(repo.get_user_profile())
    target_date = parse_iso_date(date_ref, "date_ref") if date_ref else local_today

    repo.save_daily_compliance({
        "date_ref": target_date.isoformat(),
        "sleep_schedule_ok": bool(sleep_schedule_ok),
        "supplements_ok": bool(supplements_ok),
        "exercise_ok": bool(exercise_ok),
        "fasting_window_ok": bool(fasting_window_ok),
        "notes": notes,
    })
    pillars_ok = sum(
        bool(v)
        for v in (sleep_schedule_ok, supplements_ok, exercise_ok, fasting_window_ok)
    )
    return sanitize_json_value({
        "status": "ok",
        "date_ref": target_date.isoformat(),
        "compliance_score": round((pillars_ok / 4.0) * 100.0, 1),
    })
