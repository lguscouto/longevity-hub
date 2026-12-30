"""Serviços MCP para suplementos/rotina, check-ins, conformidade, intervenções, N-of-1 e CGM."""

from __future__ import annotations

from typing import Any

from longevidade.context.experiments import evaluate_experiment, experiment_details
from longevidade.context.service import get_timeline_service
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import profile_local_date


def get_supplements_routine(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
    only_active: bool = True,
    include_audit: bool = False,
    audit_limit: int = 50,
    include_catalog: bool = False,
) -> dict[str, Any]:
    """Consulta pilha de suplementos/hormônios, pausas de rotina e tomadas na data."""
    if not 1 <= audit_limit <= 200:
        raise McpDomainError("audit_limit deve estar entre 1 e 200.")

    if not config.db_path.is_file():
        return {"date_ref": date_ref, "count": 0, "taken_ids": [], "items": []}

    repo = get_repository(config)
    if date_ref:
        target_date = parse_iso_date(date_ref, "date_ref").isoformat()
    else:
        target_date = profile_local_date(repo.get_user_profile())[0].isoformat()

    if only_active:
        items = repo.get_routine_supplements(target_date)
    else:
        items = repo.get_supplements(only_active=False)

    taken_ids = repo.get_supplement_logs_for_date(target_date)
    taken_set = set(taken_ids)
    for item in items:
        item["taken_on_date"] = item.get("id") in taken_set

    payload: dict[str, Any] = {
        "date_ref": target_date,
        "only_active": only_active,
        "count": len(items),
        "taken_ids": taken_ids,
        "items": items,
    }
    if include_audit:
        payload["audit_logs"] = repo.get_supplement_audit_logs(limit=audit_limit)
    if include_catalog:
        payload["custom_catalog"] = repo.get_custom_supplement_catalog()
    return sanitize_json_value(payload)


def get_daily_checkins(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
    days: int = 30,
) -> dict[str, Any]:
    """Consulta check-in diário de uma data específica ou histórico dos últimos dias."""
    if not 1 <= days <= 3650:
        raise McpDomainError("days deve estar entre 1 e 3650.")

    if date_ref:
        target_date = parse_iso_date(date_ref, "date_ref").isoformat()
        empty_payload = {
            "date_ref": target_date,
            "recorded": False,
            "energy_score": None,
            "readiness_self_score": None,
            "perceived_sleep_quality": None,
            "mood_score": None,
            "perceived_stress": None,
            "soreness_score": None,
            "pain_score": None,
            "symptom_severity": None,
            "illness": 0,
            "alcohol_units": 0.0,
            "caffeine_last_at": None,
            "bedtime_target_met": None,
            "notes": None,
            "tags": [],
        }
        if not config.db_path.is_file():
            return sanitize_json_value(empty_payload)
        item = get_repository(config).get_daily_checkin(target_date)
        if item is None:
            return sanitize_json_value(empty_payload)
        return sanitize_json_value({**item, "recorded": True})

    if not config.db_path.is_file():
        return {"count": 0, "items": []}
    items = get_repository(config).list_daily_checkins(days=days)
    return sanitize_json_value({"count": len(items), "days": days, "items": items})


def get_compliance_history(
    config: McpRuntimeConfig,
    *,
    days: int = 30,
) -> dict[str, Any]:
    """Consulta histórico de conformidade dos 4 pilares diários do protocolo."""
    if not 1 <= days <= 3650:
        raise McpDomainError("days deve estar entre 1 e 3650.")
    if not config.db_path.is_file():
        return {"count": 0, "average_score": None, "items": []}

    items = get_repository(config).get_daily_compliance_history(days=days)
    scores = [
        float(item["compliance_score"])
        for item in items
        if item.get("compliance_score") is not None
    ]
    avg_score = round(sum(scores) / len(scores), 1) if scores else None
    return sanitize_json_value({
        "count": len(items),
        "days": days,
        "average_score": avg_score,
        "items": items,
    })


def get_interventions(
    config: McpRuntimeConfig,
    *,
    only_active: bool = False,
    intervention_id: int | None = None,
    days_before: int = 30,
    days_during: int = 30,
    days_after: int = 30,
) -> dict[str, Any]:
    """Lista intervenções longitudinais e opcionalmente analisa antes/durante/após."""
    for field_name, val in (
        ("days_before", days_before),
        ("days_during", days_during),
        ("days_after", days_after),
    ):
        if not 7 <= val <= 180:
            raise McpDomainError(f"{field_name} deve estar entre 7 e 180 dias.")

    if not config.db_path.is_file():
        return {"count": 0, "items": [], "before_after_analysis": None}

    repo = get_repository(config)
    items = repo.get_interventions(only_active=only_active)
    before_after = None
    if intervention_id is not None:
        service = get_timeline_service(config.db_path)
        try:
            before_after = service.analyze_before_after_intervention(
                intervention_id=intervention_id,
                days_before=days_before,
                days_during=days_during,
                days_after=days_after,
            )
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc

    return sanitize_json_value({
        "count": len(items),
        "only_active": only_active,
        "items": items,
        "before_after_analysis": before_after,
    })


def get_n_of_1_experiments(
    config: McpRuntimeConfig,
    *,
    experiment_id: int | None = None,
) -> dict[str, Any]:
    """Lista experimentos N-of-1 recalculados ao vivo e confundidores opcionais."""
    if not config.db_path.is_file():
        return {"count": 0, "items": [], "confounders": None}

    repo = get_repository(config)
    experiments = repo.get_n_of_1_experiments()
    today, _ = profile_local_date(repo.get_user_profile() or {})

    evaluated: list[dict[str, Any]] = []
    for experiment in experiments:
        if experiment_id is not None and experiment.get("id") != experiment_id:
            continue
        stats, coverage = evaluate_experiment(repo, experiment, today)
        enriched = dict(experiment)
        enriched.update(experiment_details(experiment))
        enriched.update(stats)
        enriched.update(coverage)
        evaluated.append(enriched)

    confounders = None
    if experiment_id is not None:
        if not evaluated:
            raise McpDomainError(f"Experimento N-of-1 #{experiment_id} não encontrado.")
        service = get_timeline_service(config.db_path)
        try:
            confounders = service.analyze_n_of_1_confounders(experiment_id=experiment_id)
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc

    return sanitize_json_value({
        "count": len(evaluated),
        "as_of": today.isoformat(),
        "items": evaluated,
        "confounders": confounders,
    })


def get_cgm_data(
    config: McpRuntimeConfig,
    *,
    summary_limit: int = 30,
    start_date: str | None = None,
    end_date: str | None = None,
    include_readings: bool = False,
    readings_limit: int = 2000,
) -> dict[str, Any]:
    """Consulta resumos diários de CGM e opcionalmente leituras brutas por intervalo."""
    if not 1 <= summary_limit <= 365:
        raise McpDomainError("summary_limit deve estar entre 1 e 365.")
    if not 1 <= readings_limit <= 5000:
        raise McpDomainError("readings_limit deve estar entre 1 e 5000.")

    if not config.db_path.is_file():
        return {"summaries_count": 0, "summaries": [], "readings": None}

    repo = get_repository(config)
    summaries = repo.get_cgm_summaries(limit=summary_limit)
    readings_payload = None

    if include_readings:
        if not start_date or not end_date:
            raise McpDomainError("Informe start_date e end_date quando include_readings=True.")
        start = parse_iso_date(start_date, "start_date")
        end = parse_iso_date(end_date, "end_date")
        if end < start or (end - start).days > 31:
            raise McpDomainError("Para leituras brutas de CGM, o intervalo deve ter de 1 a 32 dias.")
        raw_readings = repo.get_cgm_readings_by_date_range(start.isoformat(), end.isoformat())
        truncated = len(raw_readings) > readings_limit
        readings_payload = {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "total_in_range": len(raw_readings),
            "truncated": truncated,
            "items": raw_readings[:readings_limit],
        }

    return sanitize_json_value({
        "summaries_count": len(summaries),
        "summaries": summaries,
        "readings": readings_payload,
    })
