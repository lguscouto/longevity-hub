"""Serviços MCP para timeline, contexto clínico, correlações, Zepp granular, relatórios e histórico IA."""

from __future__ import annotations

import base64
from contextlib import closing
from datetime import timedelta
import json
import sqlite3
from typing import Any

from longevidade.analytics.correlations import analyze_metric_correlations
from longevidade.context.clinical_history import clinical_history
from longevidade.context.explanations import format_deterministic_explanation
from longevidade.context.models import TimelineQueryFilter
from longevidade.context.service import get_timeline_service
from longevidade.lab_provenance import CLINICALLY_ELIGIBLE_LAB_ORIGINS
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import profile_local_date
from longevidade.reports.doctor_briefing import generate_doctor_briefing


def _encode_cursor(payload: dict[str, Any]) -> str:
    encoded = base64.urlsafe_b64encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    return encoded.rstrip("=")


def _decode_cursor(cursor: str | None, resolution: str) -> tuple[str, Any] | str | None:
    if not cursor:
        return None
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if (
            resolution == "raw"
            and isinstance(payload, dict)
            and isinstance(payload.get("timestamp"), str)
            and isinstance(payload.get("id"), (str, int))
            and not isinstance(payload.get("id"), bool)
        ):
            return payload["timestamp"], payload["id"]
        if resolution != "raw" and isinstance(payload, dict) and isinstance(payload.get("bucket"), str):
            return payload["bucket"]
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        pass
    raise McpDomainError("Cursor de série inválido para a resolução solicitada.")


def _nutrition_number(item: dict[str, Any], aliases: tuple[str, ...]) -> float | None:
    alias_set = {alias.lower().replace("_", "").replace("-", "") for alias in aliases}
    stack: list[Any] = [item]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                normalized_key = str(key).lower().replace("_", "").replace("-", "")
                if normalized_key in alias_set and not isinstance(child, (dict, list, bool)):
                    try:
                        number = float(child)
                    except (TypeError, ValueError):
                        continue
                    if number == number and abs(number) != float("inf"):
                        return number
                if isinstance(child, (dict, list)):
                    stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
    return None


def get_timeline(
    config: McpRuntimeConfig,
    *,
    mode: str = "feed",
    start_date: str | None = None,
    end_date: str | None = None,
    category: str | None = None,
    event_type: str | None = None,
    source: str | None = None,
    significance: str | None = None,
    limit: int = 100,
    offset: int = 0,
    limit_weeks: int = 8,
    limit_months: int = 6,
) -> dict[str, Any]:
    """Consulta feed da linha do tempo ou sínteses agregadas semanais/mensais."""
    if mode not in {"feed", "weekly", "monthly"}:
        raise McpDomainError("mode deve ser 'feed', 'weekly' ou 'monthly'.")
    if not 1 <= limit <= 500:
        raise McpDomainError("limit deve estar entre 1 e 500.")
    if offset < 0:
        raise McpDomainError("offset deve ser >= 0.")
    if not 1 <= limit_weeks <= 52:
        raise McpDomainError("limit_weeks deve estar entre 1 e 52.")
    if not 1 <= limit_months <= 24:
        raise McpDomainError("limit_months deve estar entre 1 e 24.")

    start_iso = parse_iso_date(start_date, "start_date").isoformat() if start_date else None
    end_iso = parse_iso_date(end_date, "end_date").isoformat() if end_date else None

    if not config.db_path.is_file():
        return {"mode": mode, "data": []}

    service = get_timeline_service(config.db_path)
    if mode == "weekly":
        return sanitize_json_value({
            "mode": "weekly",
            "weeks": service.get_weekly_summaries(start_iso, end_iso, limit_weeks),
        })
    if mode == "monthly":
        return sanitize_json_value({
            "mode": "monthly",
            "months": service.get_monthly_summaries(limit_months),
        })

    filters = TimelineQueryFilter(
        start_date=start_iso,
        end_date=end_iso,
        category=category,
        event_type=event_type,
        source=source,
        significance=significance,
        limit=limit,
        offset=offset,
    )
    return sanitize_json_value({
        "mode": "feed",
        "timeline": service.get_timeline(filters),
    })


def get_clinical_history(
    config: McpRuntimeConfig,
    *,
    metric_key: str,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Retorna histórico clínico integrado por marcador (exames, intervenções, sintomas, mudanças)."""
    clean_key = (metric_key or "").strip()
    if not clean_key:
        raise McpDomainError("metric_key é obrigatório.")
    start = parse_iso_date(start_date, "start_date")
    end = parse_iso_date(end_date, "end_date")
    if start > end:
        raise McpDomainError("start_date deve ser anterior ou igual a end_date.")
    if not config.db_path.is_file():
        return {
            "metric_key": clean_key,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "labs": [],
            "interventions": [],
            "symptoms": [],
            "symptom_events": [],
            "changes": [],
        }
    return sanitize_json_value(
        clinical_history(get_repository(config), clean_key, start, end)
    )


def get_context_insights(
    config: McpRuntimeConfig,
    *,
    metric: str | None = None,
    date_ref: str | None = None,
    include_changes: bool = True,
    include_associations: bool = True,
    include_change_points: bool = True,
    min_confidence: str | None = None,
    min_samples: int = 1,
    limit: int = 30,
) -> dict[str, Any]:
    """Consulta mudanças recentes, explicação determinística, associações pessoais e CUSUM."""
    if not 1 <= limit <= 200:
        raise McpDomainError("limit deve estar entre 1 e 200.")
    if min_samples < 1:
        raise McpDomainError("min_samples deve ser >= 1.")
    if min_confidence and min_confidence not in {"low", "moderate", "high"}:
        raise McpDomainError("min_confidence deve ser 'low', 'moderate' ou 'high'.")
    resolved_date = parse_iso_date(date_ref, "date_ref").isoformat() if date_ref else None

    if not config.db_path.is_file():
        return {
            "metric": metric,
            "date_ref": resolved_date,
            "explanation": None,
            "deterministic_summary": None,
            "recent_changes": [],
            "personal_associations": [],
            "change_points": [],
        }

    service = get_timeline_service(config.db_path)
    result: dict[str, Any] = {
        "metric": metric,
        "date_ref": resolved_date,
        "explanation": None,
        "deterministic_summary": None,
        "recent_changes": [],
        "personal_associations": [],
        "change_points": [],
    }

    if metric and resolved_date:
        try:
            explanation = service.explain_change(metric, resolved_date)
            result["explanation"] = explanation
            result["deterministic_summary"] = format_deterministic_explanation(explanation)
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc

    if metric and include_changes:
        try:
            result["recent_changes"] = service.get_metric_changes(metric, min(limit, 100))
        except ValueError as exc:
            raise McpDomainError(str(exc)) from exc

    if include_associations:
        result["personal_associations"] = service.get_personal_associations(
            metric=metric,
            min_confidence=min_confidence,
            min_samples=min_samples,
        )

    if include_change_points:
        result["change_points"] = service.get_metric_change_points(metric=metric, limit=limit)

    return sanitize_json_value(result)


def get_correlations(
    config: McpRuntimeConfig,
    *,
    target_metric: str = "hrv_ms",
    max_lag_days: int = 2,
    days: int = 90,
) -> dict[str, Any]:
    """Calcula correlações longitudinais com lag entre métricas diárias e check-ins."""
    if not 0 <= max_lag_days <= 14:
        raise McpDomainError("max_lag_days deve estar entre 0 e 14.")
    if not 7 <= days <= 1095:
        raise McpDomainError("days deve estar entre 7 e 1095.")
    if not config.db_path.is_file():
        return {"target_metric": target_metric, "max_lag_days": max_lag_days, "correlations": []}

    repo = get_repository(config)
    metrics = repo.get_daily_metrics(days=days)
    checkin_map = {item["date_ref"]: item for item in repo.list_daily_checkins(days=days)}

    merged_records: list[dict[str, Any]] = []
    for m in metrics:
        rec = dict(m)
        c = checkin_map.get(m["date_ref"])
        if c:
            rec["energy_score"] = c.get("energy_score")
            rec["perceived_stress"] = c.get("perceived_stress")
            rec["alcohol_units"] = c.get("alcohol_units")
        merged_records.append(rec)

    correlations = analyze_metric_correlations(
        merged_records,
        target_metric=target_metric,
        max_lag_days=max_lag_days,
    )
    return sanitize_json_value({
        "target_metric": target_metric,
        "max_lag_days": max_lag_days,
        "days": days,
        "correlations": correlations,
    })


def get_zepp_daily(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
) -> dict[str, Any]:
    """Retorna métricas, qualidade, episódios de sono, SpO2, lactato e Charge do Zepp no dia."""
    repo = get_repository(config)
    if date_ref:
        selected = parse_iso_date(date_ref, "date_ref")
    else:
        try:
            profile = repo.get_user_profile()
        except FileNotFoundError:
            profile = {}
        selected = profile_local_date(profile)[0]

    selected_iso = selected.isoformat()
    if not config.db_path.is_file():
        return {
            "date_ref": selected_iso,
            "metrics": None,
            "quality": [],
            "sleep_episodes": [],
            "oxygen_events": [],
            "lactate_threshold": [],
            "charge_insights": [],
        }

    events = repo.get_zepp_events(
        "sleep_episode",
        (selected - timedelta(days=1)).isoformat(),
        (selected + timedelta(days=1)).isoformat(),
        10,
    )
    episodes: list[dict[str, Any]] = []
    for event in events:
        try:
            normalized = json.loads(event["normalized_json"])
        except (ValueError, TypeError):
            continue
        if normalized.get("date_ref") == selected_iso:
            episodes.append({"id": event["id"], "device_id": event["device_id"], **normalized})

    metrics = repo.get_daily_metric_by_date(selected_iso)
    if metrics:
        for field in (
            "pai_zones_json",
            "all_day_stress_summary_json",
            "readiness_components_json",
            "hourly_steps_json",
        ):
            raw = metrics.get(field)
            if isinstance(raw, str):
                try:
                    metrics[field.removesuffix("_json")] = json.loads(raw)
                except json.JSONDecodeError:
                    metrics[field.removesuffix("_json")] = None
                metrics.pop(field, None)

    oxygen_events: list[dict[str, Any]] = []
    for event_type in ("spo2_odi", "spo2_osa"):
        for event in repo.get_zepp_events(
            event_type,
            (selected - timedelta(days=1)).isoformat(),
            (selected + timedelta(days=1)).isoformat(),
            1000,
        ):
            try:
                normalized = json.loads(event["normalized_json"])
            except (ValueError, TypeError):
                continue
            item = normalized.get("item") if isinstance(normalized, dict) else None
            event_date = str(
                (item or {}).get("date_time")
                or (item or {}).get("date")
                or (item or {}).get("timestamp")
                or ""
            )[:10]
            if event_date == selected_iso:
                oxygen_events.append({"id": event["id"], "event_type": event_type, "item": item})

    additional_events: dict[str, list[dict[str, Any]]] = {
        "lactate_threshold": [],
        "charge_insight": [],
    }
    for event_type in additional_events:
        for event in repo.get_zepp_events(
            event_type,
            selected_iso,
            (selected + timedelta(days=1)).isoformat(),
            100,
        ):
            try:
                normalized = json.loads(event["normalized_json"])
            except (ValueError, TypeError):
                continue
            item = normalized.get("item") if isinstance(normalized, dict) else None
            additional_events[event_type].append({
                "id": event["id"],
                "item": item if isinstance(item, dict) else normalized,
            })

    return sanitize_json_value({
        "date_ref": selected_iso,
        "metrics": metrics,
        "quality": repo.get_daily_metric_quality(selected_iso),
        "sleep_episodes": episodes,
        "oxygen_events": oxygen_events,
        "lactate_threshold": additional_events["lactate_threshold"],
        "charge_insights": additional_events["charge_insight"],
    })


def get_zepp_series(
    config: McpRuntimeConfig,
    *,
    data_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    resolution: str = "raw",
    limit: int = 500,
    cursor: str | None = None,
    list_available_types: bool = False,
) -> dict[str, Any]:
    """Consulta séries granulares Zepp (`raw`/`hour`/`day`) ou lista tipos disponíveis."""
    if not config.db_path.is_file():
        return {"data_type": data_type, "resolution": resolution, "points": [], "next_cursor": None}

    if list_available_types:
        with closing(sqlite3.connect(config.db_path, timeout=10.0)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT provider, data_type, COUNT(*) AS points_count,
                       MIN(start_time) AS min_start_time, MAX(start_time) AS max_start_time
                FROM health_data_points
                WHERE provider != 'daily_projection'
                GROUP BY provider, data_type
                ORDER BY provider, data_type;
                """
            ).fetchall()
        return sanitize_json_value({"available_types": [dict(r) for r in rows]})

    if not data_type or not start_date or not end_date:
        raise McpDomainError(
            "Informe data_type, start_date e end_date (ou use list_available_types=True)."
        )
    if resolution not in {"raw", "hour", "day"}:
        raise McpDomainError("resolution deve ser 'raw', 'hour' ou 'day'.")
    if not 1 <= limit <= 2000:
        raise McpDomainError("limit deve estar entre 1 e 2000.")

    start = parse_iso_date(start_date, "start_date")
    end = parse_iso_date(end_date, "end_date")
    if end < start or (end - start).days >= 90:
        raise McpDomainError("O período deve ser cronológico e conter no máximo 90 dias.")

    decoded_cursor = _decode_cursor(cursor, resolution)
    rows = get_repository(config).get_zepp_series(
        data_type.strip(),
        start.isoformat(),
        (end + timedelta(days=1)).isoformat(),
        limit + 1,
        resolution=resolution,
        cursor=decoded_cursor,
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    points = [
        {
            "timestamp": row["start_time"],
            "value": row["value"],
            "unit": row.get("unit"),
            "source": row.get("source"),
            "min": row.get("min"),
            "mean": row.get("mean"),
            "max": row.get("max"),
            "count": row.get("count"),
        }
        for row in rows
    ]
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        next_cursor = (
            _encode_cursor({"timestamp": last["start_time"], "id": str(last.get("id") or "")})
            if resolution == "raw"
            else _encode_cursor({"bucket": last["start_time"]})
        )
    return sanitize_json_value({
        "data_type": data_type.strip(),
        "resolution": resolution,
        "count": len(points),
        "points": points,
        "next_cursor": next_cursor,
    })


def get_zepp_nutrition(
    config: McpRuntimeConfig,
    *,
    start_date: str,
    end_date: str,
    limit: int = 500,
) -> dict[str, Any]:
    """Consulta refeições e totais de macronutrientes registrados no Zepp (até 90 dias)."""
    if not 1 <= limit <= 2000:
        raise McpDomainError("limit deve estar entre 1 e 2000.")
    start = parse_iso_date(start_date, "start_date")
    end = parse_iso_date(end_date, "end_date")
    if end < start or (end - start).days >= 90:
        raise McpDomainError("O período deve ser cronológico e conter no máximo 90 dias.")
    if not config.db_path.is_file():
        return {"items": [], "totals": {"items_count": 0}}

    rows = get_repository(config).get_zepp_events(
        "nutrition", start.isoformat(), (end + timedelta(days=1)).isoformat(), limit
    )
    items: list[dict[str, Any]] = []
    for row in rows:
        row_copy = dict(row)
        raw_norm = row_copy.pop("normalized_json", None)
        try:
            normalized = json.loads(raw_norm) if raw_norm else None
            row_copy["item"] = normalized.get("item", normalized) if isinstance(normalized, dict) else normalized
        except (ValueError, TypeError):
            row_copy["item"] = None
        items.append(row_copy)

    aliases = {
        "calories_kcal": ("calories_kcal", "caloriesKcal", "kcal"),
        "protein_g": ("protein_g", "proteinGrams"),
        "carbohydrates_g": ("carbohydrates_g", "carbohydrate_g", "carbohydrateGrams", "carbs_g"),
        "fat_g": ("fat_g", "fatGrams"),
    }
    totals: dict[str, Any] = {"items_count": len(items)}
    for result_key, names in aliases.items():
        values = [
            _nutrition_number(row["item"], names)
            for row in items
            if isinstance(row.get("item"), dict)
        ]
        present = [val for val in values if val is not None]
        totals[result_key] = round(sum(present), 2) if present else None

    return sanitize_json_value({"items": items, "totals": totals})


def get_doctor_briefing(
    config: McpRuntimeConfig,
    *,
    patient_name: str | None = None,
    patient_age: float | None = None,
    questions: list[str] | None = None,
    selected_lab_ids: list[int] | None = None,
    selected_event_ids: list[str] | None = None,
    list_options: bool = False,
    options_query: str | None = None,
    collected_from: str | None = None,
    collected_until: str | None = None,
) -> dict[str, Any]:
    """Gera o relatório Doctor Briefing em Markdown ou lista opções selecionáveis."""
    if questions is not None:
        if len(questions) > 10:
            raise McpDomainError("Informe no máximo 10 perguntas para a consulta.")
        if any(len(q) > 300 for q in questions):
            raise McpDomainError("Cada pergunta deve ter no máximo 300 caracteres.")

    if not config.db_path.is_file():
        if list_options:
            return {"labs": [], "labs_truncated": False, "events": []}
        return {"markdown": "# Resumo Sintético de Longevidade\n\n(Banco de dados não inicializado)"}

    repo = get_repository(config)
    if list_options:
        start_iso = parse_iso_date(collected_from, "collected_from").isoformat() if collected_from else None
        end_iso = parse_iso_date(collected_until, "collected_until").isoformat() if collected_until else None
        if start_iso and end_iso and start_iso > end_iso:
            raise McpDomainError("collected_from deve ser anterior ou igual a collected_until.")
        labs = repo.get_lab_results(
            limit=501,
            record_origins=CLINICALLY_ELIGIBLE_LAB_ORIGINS,
            collected_from=start_iso,
            collected_until=end_iso,
            name_query=options_query.strip() if options_query else None,
        )
        with repo._get_connection() as conn:
            events = [
                dict(row)
                for row in conn.execute(
                    "SELECT id, date_ref, title, source FROM health_events ORDER BY date_ref DESC, id LIMIT 500;"
                ).fetchall()
            ]
        return sanitize_json_value({
            "labs": [
                {
                    "id": row["id"],
                    "metric_name": row["metric_name"],
                    "collected_at": row["collected_at"],
                    "record_origin": row["record_origin"],
                }
                for row in labs[:500]
            ],
            "labs_truncated": len(labs) > 500,
            "events": events,
        })

    markdown = generate_doctor_briefing(
        repo,
        patient_name=patient_name,
        patient_age=patient_age,
        questions=questions or [],
        selected_lab_ids=selected_lab_ids,
        selected_event_ids=selected_event_ids,
    )
    return sanitize_json_value({"markdown": markdown})


def get_ai_history_and_reports(
    config: McpRuntimeConfig,
    *,
    history_limit: int = 30,
    reports_limit: int = 20,
    report_id: int | None = None,
    latest_report_only: bool = False,
) -> dict[str, Any]:
    """Consulta histórico de interações e relatórios de IA salvos (sem nunca expor chaves)."""
    if not 1 <= history_limit <= 200:
        raise McpDomainError("history_limit deve estar entre 1 e 200.")
    if not 1 <= reports_limit <= 100:
        raise McpDomainError("reports_limit deve estar entre 1 e 100.")
    if not config.db_path.is_file():
        return {"settings_summary": {}, "insights_history": [], "reports": [], "report": None}

    repo = get_repository(config)
    raw_settings = repo.get_ai_settings() or {}
    # Apenas metadados operacionais — estritamente sem chaves, máscaras ou flags secretas.
    settings_summary = {
        "active_provider": raw_settings.get("active_provider"),
        "selected_model": raw_settings.get("selected_model"),
        "privacy_mode": "full" if raw_settings.get("privacy_mode") == "full" else "minimal",
    }

    if report_id is not None:
        report = repo.get_ai_report_by_id(report_id)
        if not report:
            raise McpDomainError(f"Relatório de IA #{report_id} não encontrado.")
        return sanitize_json_value({
            "settings_summary": settings_summary,
            "report": report,
        })

    if latest_report_only:
        return sanitize_json_value({
            "settings_summary": settings_summary,
            "latest_report": repo.get_latest_ai_report(),
        })

    return sanitize_json_value({
        "settings_summary": settings_summary,
        "insights_history": repo.get_ai_insights_history(limit=history_limit),
        "reports": repo.get_ai_reports(limit=reports_limit),
    })
