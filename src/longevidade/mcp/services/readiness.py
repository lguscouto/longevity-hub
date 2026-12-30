"""Serviços MCP de prontidão Hub 3.0, métricas diárias, qualidade, passos e energia."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from longevidade.calculators.circadian import calculate_circadian_windows
from longevidade.calculators.energy_and_stress import calculate_energy_bank
from longevidade.mcp.config import McpRuntimeConfig, get_repository
from longevidade.mcp.formatting import McpDomainError, parse_iso_date, sanitize_json_value
from longevidade.metrics.dashboard_service import (
    build_dashboard_day,
    build_dashboard_insights,
    build_dashboard_series,
    build_dashboard_weekly,
    profile_local_date,
    profile_timezone,
)
from longevidade.metrics.steps_analytics import compute_steps_analytics

_PRESSURE_FIELDS = ("systolic_bp", "diastolic_bp")
_PRESSURE_REFERENCE_PREFIX = "manual-bp:"
_EXPECTED_QUALITY_METRICS = (
    "hrv_ms",
    "rhr_bpm",
    "steps",
    "sleep_minutes",
    "spo2_avg_pct",
    "respiratory_rate_rpm",
    "pai_score",
)


def _attach_metric_provenance(
    rows: list[dict[str, Any]],
    quality_map: dict[str, dict[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    enriched: list[dict[str, Any]] = []
    for row in rows:
        copy_row = dict(row)
        day_quality = quality_map.get(str(copy_row.get("date_ref") or ""), {})
        copy_row["metric_provenance"] = {
            metric_key: {k: v for k, v in item.items() if k != "original_reference"}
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


def get_dashboard_day(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
) -> dict[str, Any]:
    parsed_date = parse_iso_date(date_ref, "date_ref") if date_ref else None
    repo = get_repository(config)
    try:
        return sanitize_json_value(
            build_dashboard_day(repo, date_ref=parsed_date, zepp_data_dir=config.zepp_data_dir)
        )
    except (ValueError, FileNotFoundError) as exc:
        raise McpDomainError(str(exc)) from exc


def get_dashboard_series(
    config: McpRuntimeConfig,
    *,
    metric: str,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    start = parse_iso_date(start_date, "start_date")
    end = parse_iso_date(end_date, "end_date")
    repo = get_repository(config)
    try:
        return sanitize_json_value(
            build_dashboard_series(
                repo,
                metric=metric,
                start_date=start,
                end_date=end,
                zepp_data_dir=config.zepp_data_dir,
            )
        )
    except (ValueError, FileNotFoundError) as exc:
        raise McpDomainError(str(exc)) from exc


def get_dashboard_insights(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
    limit: int = 3,
) -> dict[str, Any]:
    parsed_date = parse_iso_date(date_ref, "date_ref") if date_ref else None
    repo = get_repository(config)
    try:
        return sanitize_json_value(
            build_dashboard_insights(
                repo,
                date_ref=parsed_date,
                limit=limit,
                zepp_data_dir=config.zepp_data_dir,
            )
        )
    except (ValueError, FileNotFoundError) as exc:
        raise McpDomainError(str(exc)) from exc


def get_dashboard_weekly(
    config: McpRuntimeConfig,
    *,
    week_of: str | None = None,
) -> dict[str, Any]:
    parsed_date = parse_iso_date(week_of, "week_of") if week_of else None
    repo = get_repository(config)
    try:
        return sanitize_json_value(
            build_dashboard_weekly(repo, week_of=parsed_date, zepp_data_dir=config.zepp_data_dir)
        )
    except (ValueError, FileNotFoundError) as exc:
        raise McpDomainError(str(exc)) from exc


def get_energy_circadian(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
    wake_time: str | None = None,
    target_bedtime: str | None = None,
) -> dict[str, Any]:
    repo = get_repository(config)
    if date_ref:
        resolved_date = parse_iso_date(date_ref, "date_ref").isoformat()
    else:
        try:
            profile = repo.get_user_profile()
        except FileNotFoundError:
            profile = {}
        resolved_date = profile_local_date(profile)[0].isoformat()

    try:
        today_metric = repo.get_daily_metric_by_date(resolved_date)
        checkin = repo.get_daily_checkin(resolved_date)
    except FileNotFoundError:
        today_metric = None
        checkin = None

    return sanitize_json_value({
        "date_ref": resolved_date,
        "energy_bank": calculate_energy_bank(today_metric, checkin),
        "circadian": calculate_circadian_windows(wake_time, target_bedtime),
    })


def get_daily_metrics(
    config: McpRuntimeConfig,
    *,
    days: int | None = 30,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    if start_date is not None or end_date is not None:
        if start_date is None or end_date is None:
            raise McpDomainError("Informe tanto start_date quanto end_date ao consultar por intervalo.")
        start = parse_iso_date(start_date, "start_date")
        end = parse_iso_date(end_date, "end_date")
        if not 0 <= (end - start).days < 366:
            raise McpDomainError("O intervalo deve conter de 1 a 366 dias em ordem cronológica.")
        date_range: tuple[str, str] | None = (start.isoformat(), end.isoformat())
        effective_days = 3650
    else:
        if days is not None and not 1 <= days <= 3650:
            raise McpDomainError("days deve estar entre 1 e 3650.")
        date_range = None
        effective_days = days if days is not None else 30

    if not config.db_path.is_file():
        return {"count": 0, "items": []}

    repo = get_repository(config)
    rows, quality_map = repo.get_daily_metrics_with_quality(
        days=effective_days,
        date_range=date_range,
    )
    enriched = _attach_metric_provenance(rows, quality_map)
    if enriched:
        dates = [str(row["date_ref"]) for row in enriched]
        sessions = repo.workout_days(min(dates), max(dates))
        for row in enriched:
            row["training_sessions"] = sessions.get(
                row["date_ref"], {"count": 0, "duration_min": 0}
            )
    return sanitize_json_value({
        "count": len(enriched),
        "items": enriched,
    })


def get_daily_quality(
    config: McpRuntimeConfig,
    *,
    date_ref: str | None = None,
) -> dict[str, Any]:
    repo = get_repository(config)
    if date_ref:
        resolved_date = parse_iso_date(date_ref, "date_ref").isoformat()
    else:
        try:
            profile = repo.get_user_profile()
        except FileNotFoundError:
            profile = {}
        resolved_date = profile_local_date(profile)[0].isoformat()

    daily_row = None
    items_raw: list[dict[str, Any]] = []
    last_sync_at = None
    if config.db_path.is_file():
        items_raw = repo.get_daily_metric_quality(resolved_date)
        daily_row = repo.get_daily_metric_by_date(resolved_date)
        runs = repo.get_pipeline_runs(limit=1)
        if runs and runs[0].get("run_at"):
            last_sync_at = str(runs[0]["run_at"])

    metric_items = [
        {
            "date_ref": item["date_ref"],
            "metric_key": item["metric_key"],
            "source": item.get("source", "Zepp"),
            "observed_at": item.get("observed_at"),
            "sample_count": item.get("sample_count"),
            "coverage_pct": item.get("coverage_pct"),
            "quality_status": item.get("quality_status", "high"),
            "warnings": item.get("warnings") or [],
        }
        for item in items_raw
        if item.get("metric_key") in _EXPECTED_QUALITY_METRICS
        and not (
            daily_row is not None
            and item.get("metric_key") == "sleep_minutes"
            and daily_row.get("sleep_minutes") is None
        )
    ]

    metrics_available = len([item for item in metric_items if item["quality_status"] != "unavailable"])
    total_coverage = sum(item["coverage_pct"] for item in metric_items if item["coverage_pct"] is not None)
    coverage_pct = round(total_coverage / len(_EXPECTED_QUALITY_METRICS), 1)
    all_warnings = sorted({w for item in metric_items for w in item["warnings"]})
    sources = sorted({item["source"] for item in metric_items if item["source"]})

    if metrics_available >= 5 and coverage_pct >= 75.0:
        confidence = "high"
    elif metrics_available >= 3 and coverage_pct >= 40.0:
        confidence = "medium"
    elif metrics_available > 0:
        confidence = "low"
    else:
        confidence = "unavailable"

    return sanitize_json_value({
        "date_ref": resolved_date,
        "coverage_pct": coverage_pct,
        "confidence": confidence,
        "metrics_available": metrics_available,
        "metrics_expected": len(_EXPECTED_QUALITY_METRICS),
        "warnings": all_warnings,
        "sources": sources,
        "items": metric_items,
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "last_sync_at": last_sync_at,
    })


def get_steps_analytics(
    config: McpRuntimeConfig,
    *,
    days: int | None = None,
) -> dict[str, Any]:
    if days is not None and not 1 <= days <= 3650:
        raise McpDomainError("days deve estar entre 1 e 3650.")
    repo = get_repository(config)
    try:
        tz = profile_timezone(repo.get_user_profile())
    except FileNotFoundError:
        tz = profile_timezone({})
    return sanitize_json_value(
        compute_steps_analytics(
            repo,
            days=days,
            zepp_data_dir=config.zepp_data_dir,
            app_timezone=tz,
        )
    )
