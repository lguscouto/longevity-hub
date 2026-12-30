"""Serviço compartilhado de prontidão, séries, insights e resumo semanal do Hub 3.0.

Reutilizado tanto pelos endpoints FastAPI (`/api/dashboard/*` e `/api/daily-guidance`)
quanto pelo servidor MCP local, mantendo regras de elegibilidade e pontuação idênticas.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
import math
from pathlib import Path
import sys
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from longevidade.db.repository import LongevityRepository
from longevidade.metrics.nightly_observations import add_night_series, sleep_nights
from longevidade.metrics.nightly_scoring import (
    NIGHTLY_SCORING_VERSION,
    OBJECTIVE_WEIGHTS,
    build_nightly_readiness,
    score_nightly_indicator,
)
from longevidade.metrics.scoring import _finite_number, score_indicator
from longevidade.metrics.steps_analytics import load_zepp_step_details, resolve_daily_step_goal

_WEEKLY_SLEEP_STATUS = {
    "no_observation": "sem medição",
    "quality_unknown": "qualidade indisponível",
    "not_verifiable": "qualidade não verificável",
    "invalid": "medição inválida",
}

SERIES_METRICS = {
    *OBJECTIVE_WEIGHTS,
    "readiness",
    "sleep_minutes",
    "hrv_ms",
    "rhr_bpm",
    "steps",
    "respiratory_rate_rpm",
}

METRIC_LABELS = {
    "sleep_composite": "Sono noturno",
    "hrv_nightly": "VFC RMSSD noturna",
    "readiness_heart_rate": "Frequência cardíaca da prontidão",
    "readiness": "Prontidão diária",
    "sleep_minutes": "Duração do sono",
    "hrv_ms": "VFC RMSSD",
    "rhr_bpm": "FC de repouso",
    "steps": "Passos",
    "respiratory_rate_rpm": "Frequência respiratória",
}


def profile_timezone(profile: dict[str, Any]) -> ZoneInfo:
    name = str(profile.get("timezone") or "America/Sao_Paulo")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("America/Sao_Paulo")


def profile_local_date(profile: dict[str, Any]) -> tuple[date, str]:
    zone = profile_timezone(profile)
    return datetime.now(zone).date(), zone.key


def rows_by_date(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row["date_ref"]): row for row in rows if row.get("date_ref")}


def provenance_for_day(metric: dict[str, Any] | None, metric_key: str) -> dict[str, Any]:
    provenance = (metric or {}).get("metric_provenance") or {}
    return provenance.get(metric_key) or {}


def attach_provenance(
    repo: LongevityRepository,
    rows: list[dict[str, Any]],
    *,
    zepp_data_dir: Path,
    include_zepp_summaries: bool = True,
) -> list[dict[str, Any]]:
    quality_map = repo.get_daily_metric_quality_map(
        [str(row["date_ref"]) for row in rows if row.get("date_ref")],
        include_reference=include_zepp_summaries,
    )
    enriched = []
    legacy_rhr = {}
    for row in rows:
        key = str(row.get("date_ref") or "")
        quality = {
            metric_key: item
            for metric_key, item in quality_map.get(key, {}).items()
            if row.get(metric_key) is not None
        }
        enriched.append({**row, "metric_provenance": quality})
        rhr = quality.get("rhr_bpm", {})
        if (
            include_zepp_summaries
            and rhr.get("source") == "Zepp"
            and rhr.get("quality_status") == "not_verifiable"
            and rhr.get("method") == "zepp_daily_summary"
            and rhr.get("original_reference")
            and rhr.get("device_id")
        ):
            try:
                day = date.fromisoformat(key)
            except ValueError:
                continue
            legacy_rhr[day] = (row["rhr_bpm"], rhr)

    if legacy_rhr:
        repo_root = str(Path(__file__).resolve().parents[3])
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        from integrations.zepp.scripts.health_metrics import read_resting_heart_rate_methods

        actual_methods = read_resting_heart_rate_methods(zepp_data_dir, list(legacy_rhr))
        for day, (value, method) in actual_methods.items():
            stored_value, provenance = legacy_rhr[day]
            if value == stored_value:
                provenance["method"] = method
                provenance["method_evidence"] = "retained_zepp_snapshot"
    return enriched


def load_readiness_rows(
    repo: LongevityRepository,
    first_day: date,
    last_day: date,
    timezone_name: str,
    *,
    zepp_data_dir: Path,
    night_first_day: date | None = None,
) -> list[dict[str, Any]]:
    first, last = first_day.isoformat(), last_day.isoformat()
    rows = attach_provenance(
        repo,
        repo.get_daily_metrics_between(first, last),
        zepp_data_dir=zepp_data_dir,
    )
    index = {row["date_ref"]: row for row in rows}
    night_first = max(first_day, night_first_day or first_day)
    if night_first > last_day:
        return list(index.values())

    start = (night_first - timedelta(days=2)).isoformat()
    end = (last_day + timedelta(days=2)).isoformat()
    episodes = repo.get_zepp_events("sleep_episode", start, end, limit=-1)
    nights = sleep_nights(episodes, ZoneInfo(timezone_name), night_first.isoformat(), last)
    if nights:
        begin = (min(item["start"].date() for item in nights.values()) - timedelta(days=1)).isoformat()
        finish = (max(item["end"].date() for item in nights.values()) + timedelta(days=2)).isoformat()
        windows = [(item["start"].isoformat(), item["end"].isoformat()) for item in nights.values()]
        add_night_series(
            nights,
            repo.get_zepp_series("hrv_rmssd.value", begin, finish, limit=-1, time_windows=windows),
            rmssd=True,
        )
        add_night_series(
            nights,
            repo.get_zepp_series("heart_rate_band.value", begin, finish, limit=-1, time_windows=windows),
            rmssd=False,
        )
        for key, night in nights.items():
            index.setdefault(key, {"date_ref": key})["sleep_night"] = night
    return list(index.values())


def readiness_for_day(
    day: date,
    indexed: dict[str, dict[str, Any]],
    profile: dict[str, Any],
    checkins: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    key = day.isoformat()
    metric = indexed.get(key)
    history_start = (day - timedelta(days=60)).isoformat()
    history = [row for day_key, row in indexed.items() if history_start <= day_key < key]
    adult_age = None
    try:
        birthdate = date.fromisoformat(str(profile.get("birthdate") or "")[:10])
        adult_age = day.year - birthdate.year - ((day.month, day.day) < (birthdate.month, birthdate.day))
    except ValueError:
        pass
    readiness = build_nightly_readiness(
        metric,
        history,
        checkins.get(key),
        date_ref=day,
        sleep_target_hours=profile.get("target_sleep_hours"),
        adult_age=adult_age,
    )
    for metric_key, indicator in readiness["indicators"].items():
        provenance = indicator.get("metric_provenance") or provenance_for_day(metric, metric_key)
        indicator["metric_provenance"] = provenance
        indicator["source"] = indicator.get("source") or provenance.get("source")
        indicator["method"] = indicator.get("method") or provenance.get("method")
    return readiness


def _readiness_comparison_key(readiness: dict[str, Any]) -> tuple[Any, ...] | None:
    if readiness.get("score") is None:
        return None
    indicators = readiness.get("indicators") or {}
    components = []
    for item in readiness.get("components") or []:
        metric_key = str(item.get("metric_key") or "")
        indicator = indicators.get(metric_key) or {}
        baseline = indicator.get("baseline") or {}
        reference = indicator.get("reference") or {}
        provenance = indicator.get("metric_provenance") or {}
        reference_key = tuple(sorted((str(key), repr(value)) for key, value in reference.items()))
        components.append((
            metric_key,
            round(float(item.get("weight") or 0), 4),
            indicator.get("method"),
            indicator.get("score_evidence"),
            baseline.get("window_days"),
            reference_key,
            provenance.get("source"),
            provenance.get("method"),
            provenance.get("device_id"),
            provenance.get("quality_status"),
            (
                None
                if readiness.get("method_version") == NIGHTLY_SCORING_VERSION
                else provenance.get("coverage_pct")
            ),
            tuple(
                (key, (part.get("baseline") or {}).get("window_days"))
                for key, part in (indicator.get("sleep_components") or {}).items()
            ),
        ))
    return (
        readiness.get("method_version"),
        (readiness.get("coverage") or {}).get("status"),
        tuple(sorted(components)),
    )


def _insight(
    rule_id: str,
    category: str,
    relevance: str,
    start_date: date,
    end_date: date,
    metric_keys: list[str],
    evidence: list[dict[str, Any]],
    message: str,
) -> dict[str, Any]:
    return {
        "id": f"{rule_id}:{start_date.isoformat()}",
        "rule_id": f"{rule_id}@2",
        "category": category,
        "relevance": relevance,
        "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
        "metrics": metric_keys,
        "evidence": evidence,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "message": message,
    }


def _resolve_eligible_sleep(
    row: dict[str, Any] | None,
) -> tuple[Any, bool, str | None, str | None]:
    sleep_night = (row or {}).get("sleep_night") or {}
    night_sleep = sleep_night.get("sleep_minutes")
    night_sleep_valid = (
        isinstance(night_sleep, (int, float))
        and math.isfinite(night_sleep)
        and 0 < night_sleep <= 1080
    )
    sleep_value = row.get("sleep_minutes") if row else None
    sleep_provenance = provenance_for_day(row, "sleep_minutes")
    sleep_quality = sleep_provenance.get("quality_status")
    daily_sleep_eligible = (
        isinstance(sleep_value, (int, float))
        and math.isfinite(sleep_value)
        and 0 < sleep_value <= 1080
        and sleep_quality in {"high", "verified", "accepted", "medium", "partial"}
    )
    sleep_eligible = daily_sleep_eligible or night_sleep_valid
    if not daily_sleep_eligible and night_sleep_valid:
        sleep_value = night_sleep
    sleep_device = (
        sleep_provenance.get("device_id")
        or (sleep_night.get("device_id") if night_sleep_valid else None)
    ) if sleep_value is not None else None
    return sleep_value, sleep_eligible, sleep_quality, sleep_device


def _nightly_sustained_episode(
    nightly_key: str,
    threshold: float,
    direction: str,
    selected_day: date,
    rows: list[dict[str, Any]],
    indexed: dict[str, dict[str, Any]],
    target_sleep_hours: float | None,
) -> tuple[list[tuple[date, float, float]], str | None] | None:
    episode: list[tuple[date, float, float]] = []
    episode_key: tuple[Any, Any, Any] | None = None
    episodes: list[tuple[list[tuple[date, float, float]], str | None]] = []

    for offset in range(29, -1, -1):
        day = selected_day - timedelta(days=offset)
        day_iso = day.isoformat()
        history_start = (day - timedelta(days=60)).isoformat()
        scored = score_nightly_indicator(
            nightly_key,
            indexed.get(day_iso) or {},
            [row for row in rows if history_start <= str(row.get("date_ref") or "") < day_iso],
            day,
            target_sleep_hours,
        )
        value = scored.get("value")
        delta: float | None = None
        if scored.get("score") is not None and isinstance(value, (int, float)) and math.isfinite(value):
            if nightly_key == "hrv_nightly":
                raw_delta = scored.get("delta_pct")
                if isinstance(raw_delta, (int, float)) and math.isfinite(raw_delta):
                    delta = float(raw_delta)
            else:
                baseline_median = (scored.get("baseline") or {}).get("median")
                if (
                    isinstance(baseline_median, (int, float))
                    and math.isfinite(baseline_median)
                    and baseline_median > 0
                ):
                    delta = (float(value) / float(baseline_median) - 1.0) * 100.0

        active = delta is not None and (
            delta >= threshold if direction == "above" else delta <= threshold
        )
        if active and delta is not None and isinstance(value, (int, float)):
            provenance = scored.get("metric_provenance") or {}
            series_key = (
                provenance.get("source") or scored.get("source"),
                provenance.get("method") or scored.get("method"),
                provenance.get("device_id"),
            )
            if episode and series_key != episode_key:
                if len(episode) >= 3:
                    episodes.append((episode, episode_key[1] if episode_key else None))
                episode = []
            episode_key = series_key
            episode.append((day, round(float(value), 1), round(delta, 1)))
            continue

        if len(episode) >= 3:
            episodes.append((episode, episode_key[1] if episode_key else None))
        episode = []
        episode_key = None

    if len(episode) >= 3:
        episodes.append((episode, episode_key[1] if episode_key else None))
    if not episodes:
        return None
    latest_episode, method = max(episodes, key=lambda item: item[0][-1][0])
    if latest_episode[-1][0] < selected_day - timedelta(days=2):
        return None
    return latest_episode, method


def build_dashboard_day(
    repo: LongevityRepository,
    *,
    date_ref: date | None = None,
    zepp_data_dir: Path,
    local_date_fn: Callable[[dict[str, Any]], tuple[date, str]] = profile_local_date,
    load_rows_fn: Callable[..., list[dict[str, Any]]] | None = None,
    step_details_fn: Callable[[], tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]] | None = None,
    readiness_for_day_fn: Callable[..., dict[str, Any]] = readiness_for_day,
    score_indicator_fn: Callable[..., dict[str, Any]] = score_indicator,
    resolve_step_goal_fn: Callable[..., tuple[int, str]] = resolve_daily_step_goal,
) -> dict[str, Any]:
    profile = repo.get_user_profile()
    local_today, timezone_name = local_date_fn(profile)
    selected_day = date_ref or local_today
    if selected_day > local_today:
        raise ValueError("A data da dashboard não pode estar no futuro.")

    start_date = selected_day - timedelta(days=90)
    if load_rows_fn is not None:
        rows = load_rows_fn(
            repo,
            start_date,
            selected_day,
            timezone_name,
            night_first_day=selected_day - timedelta(days=37),
        )
    else:
        rows = load_readiness_rows(
            repo,
            start_date,
            selected_day,
            timezone_name,
            zepp_data_dir=zepp_data_dir,
            night_first_day=selected_day - timedelta(days=37),
        )
    indexed = rows_by_date(rows)
    checkins = {
        item["date_ref"]: item
        for item in repo.get_daily_checkins_between(start_date.isoformat(), selected_day.isoformat())
    }
    readiness = readiness_for_day_fn(selected_day, indexed, profile, checkins)
    metric = indexed.get(selected_day.isoformat())
    indicators: dict[str, Any] = readiness["indicators"]
    for metric_key in ("steps",):
        step_details, _ = (
            step_details_fn() if step_details_fn is not None else load_zepp_step_details(zepp_data_dir)
        )
        step_goal, step_goal_source = resolve_step_goal_fn(selected_day.isoformat(), step_details)
        indicators[metric_key] = score_indicator_fn(
            metric_key,
            metric,
            [row for row in rows if row.get("date_ref") != selected_day.isoformat()],
            date_ref=selected_day,
            steps_target=step_goal,
            steps_target_source=step_goal_source,
        )

    previous_day = selected_day - timedelta(days=1)
    previous = readiness_for_day_fn(previous_day, indexed, profile, checkins)
    current_key = _readiness_comparison_key(readiness)
    previous_key = _readiness_comparison_key(previous)
    previous_score = (
        previous.get("score") if current_key is not None and current_key == previous_key else None
    )
    previous_week = []
    if current_key is not None:
        for offset in range(1, 8):
            day_readiness = readiness_for_day_fn(selected_day - timedelta(days=offset), indexed, profile, checkins)
            if _readiness_comparison_key(day_readiness) == current_key:
                previous_week.append(int(day_readiness["score"]))
    previous_week_average = round(sum(previous_week) / len(previous_week), 1) if len(previous_week) >= 4 else None
    readiness["comparisons"] = {
        "previous_day": {
            "score": previous_score,
            "comparable": previous_score is not None,
            "delta": readiness["score"] - previous_score
            if readiness.get("score") is not None and previous_score is not None
            else None,
        },
        "previous_7_days": {
            "average": previous_week_average,
            "days_with_score": len(previous_week),
            "comparable_days": len(previous_week),
            "delta": readiness["score"] - previous_week_average
            if readiness.get("score") is not None and previous_week_average is not None
            else None,
        },
    }
    readiness["as_of"] = selected_day.isoformat()
    readiness["timezone"] = timezone_name
    readiness["indicators"] = indicators
    readiness["data_quality"] = {
        "data_date": selected_day.isoformat(),
        "day_status": "partial" if selected_day == local_today else "closed",
        "source": metric.get("source") if metric else None,
        "observations": sum(indicator.get("value") is not None for indicator in indicators.values()),
        "scored_indicators": sum(indicator.get("score") is not None for indicator in indicators.values()),
    }
    for metric_key, indicator in indicators.items():
        if metric_key == "energy_perceived":
            continue
        provenance = indicator.get("metric_provenance") or provenance_for_day(metric, metric_key)
        indicator["metric_provenance"] = provenance
        indicator["source"] = indicator.get("source") or provenance.get("source")
        indicator["method"] = indicator.get("method") or provenance.get("method")
        recent_rows = [
            row
            for row in rows
            if (selected_day - timedelta(days=6)).isoformat()
            <= str(row.get("date_ref") or "")
            <= selected_day.isoformat()
        ]
        if metric_key in OBJECTIVE_WEIGHTS:
            points = []
            for row in sorted(recent_rows, key=lambda item: item["date_ref"]):
                key = row["date_ref"]
                day_result = score_nightly_indicator(
                    metric_key,
                    row,
                    [],
                    date.fromisoformat(key),
                    _finite_number(profile.get("target_sleep_hours")),
                )
                current_provenance = day_result.get("metric_provenance") or {}
                if day_result["value"] is not None and all(
                    current_provenance.get(field) == provenance.get(field)
                    for field in ("source", "method", "device_id")
                ):
                    points.append({"date_ref": key, "value": day_result["value"]})
            indicator["sparkline"] = points
        else:
            indicator["sparkline"] = [
                {"date_ref": row["date_ref"], "value": row.get(metric_key)}
                for row in recent_rows
                if row.get(metric_key) is not None
            ]
    return readiness


def build_dashboard_series(
    repo: LongevityRepository,
    *,
    metric: str,
    start_date: date,
    end_date: date,
    zepp_data_dir: Path,
    local_date_fn: Callable[[dict[str, Any]], tuple[date, str]] = profile_local_date,
    load_rows_fn: Callable[..., list[dict[str, Any]]] | None = None,
    attach_provenance_fn: Callable[..., list[dict[str, Any]]] | None = None,
    step_details_fn: Callable[[], tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]] | None = None,
    readiness_for_day_fn: Callable[..., dict[str, Any]] = readiness_for_day,
    score_indicator_fn: Callable[..., dict[str, Any]] = score_indicator,
    resolve_step_goal_fn: Callable[..., tuple[int, str]] = resolve_daily_step_goal,
) -> dict[str, Any]:
    if metric not in SERIES_METRICS:
        raise ValueError("Indicador não suportado.")
    period_days = (end_date - start_date).days
    if period_days < 0 or period_days > 365:
        raise ValueError("O período deve ter de 1 a 366 dias.")

    profile = repo.get_user_profile()
    local_today, timezone_name = local_date_fn(profile)
    if end_date > local_today:
        raise ValueError("O fim do período não pode estar no futuro.")
    history_start = start_date - timedelta(days=60)
    if metric == "readiness" or metric in OBJECTIVE_WEIGHTS:
        if load_rows_fn is not None:
            rows = load_rows_fn(
                repo,
                history_start,
                end_date,
                timezone_name,
                night_first_day=start_date - timedelta(days=30),
            )
        else:
            rows = load_readiness_rows(
                repo,
                history_start,
                end_date,
                timezone_name,
                zepp_data_dir=zepp_data_dir,
                night_first_day=start_date - timedelta(days=30),
            )
    else:
        raw_between = repo.get_daily_metrics_between(history_start.isoformat(), end_date.isoformat())
        if attach_provenance_fn is not None:
            rows = attach_provenance_fn(
                repo,
                raw_between,
                include_zepp_summaries=metric in {"sleep_minutes", "rhr_bpm"},
            )
        else:
            rows = attach_provenance(
                repo,
                raw_between,
                zepp_data_dir=zepp_data_dir,
                include_zepp_summaries=metric in {"sleep_minutes", "rhr_bpm"},
            )
    indexed = rows_by_date(rows)
    step_details = (
        (step_details_fn()[0] if step_details_fn is not None else load_zepp_step_details(zepp_data_dir)[0])
        if metric == "steps"
        else {}
    )
    checkins = {
        item["date_ref"]: item
        for item in repo.get_daily_checkins_between(history_start.isoformat(), end_date.isoformat())
    }
    points = []
    current_day = start_date
    while current_day <= end_date:
        key = current_day.isoformat()
        row = indexed.get(key)
        observed_value = None
        if metric == "readiness":
            result = readiness_for_day_fn(current_day, indexed, profile, checkins)
            value = result.get("score")
            status = result.get("state")
            confidence = result.get("confidence")
            method_version = result.get("method_version")
            has_observation = any(
                indicator.get("value") is not None
                for code, indicator in result.get("indicators", {}).items()
                if code in OBJECTIVE_WEIGHTS
            )
            measurement_method = None
        else:
            if metric in OBJECTIVE_WEIGHTS:
                start = (current_day - timedelta(days=60)).isoformat()
                scored = score_nightly_indicator(
                    metric,
                    row or {},
                    [item for item in rows if start <= item["date_ref"] < key],
                    current_day,
                    _finite_number(profile.get("target_sleep_hours")),
                )
            else:
                steps_target, steps_target_source = (
                    resolve_step_goal_fn(key, step_details) if metric == "steps" else (None, None)
                )
                scored = score_indicator_fn(
                    metric,
                    row,
                    [item for item in rows if item.get("date_ref") != key],
                    date_ref=current_day,
                    sleep_target_hours=profile.get("target_sleep_hours"),
                    steps_target=steps_target,
                    steps_target_source=steps_target_source,
                    allow_zepp_summary=True,
                )
            value = scored.get("score")
            status = scored.get("status")
            confidence = scored.get("confidence")
            method_version = scored.get("method_version")
            observed_value = scored.get("value")
            has_observation = observed_value is not None
            measurement_method = scored.get("method")
        points.append({
            "date_ref": key,
            "value": value,
            "status": status,
            "confidence": confidence,
            "method_version": method_version,
            "observed_value": observed_value,
            "measurement_method": measurement_method,
            "has_observation": has_observation,
        })
        current_day += timedelta(days=1)
    return {
        "metric": metric,
        "label": METRIC_LABELS[metric],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "points": points,
    }


def build_dashboard_insights(
    repo: LongevityRepository,
    *,
    date_ref: date | None = None,
    limit: int = 3,
    zepp_data_dir: Path,
    local_date_fn: Callable[[dict[str, Any]], tuple[date, str]] = profile_local_date,
    load_rows_fn: Callable[..., list[dict[str, Any]]] | None = None,
    score_indicator_fn: Callable[..., dict[str, Any]] = score_indicator,
) -> dict[str, Any]:
    if not 1 <= limit <= 10:
        raise ValueError("O limite de insights deve estar entre 1 e 10.")
    profile = repo.get_user_profile()
    local_today, timezone_name = local_date_fn(profile)
    selected_day = date_ref or local_today
    if selected_day > local_today:
        raise ValueError("A data da análise não pode estar no futuro.")
    start = selected_day - timedelta(days=90)
    if load_rows_fn is not None:
        rows = load_rows_fn(
            repo,
            start,
            selected_day,
            timezone_name,
            night_first_day=selected_day - timedelta(days=60),
        )
    else:
        rows = load_readiness_rows(
            repo,
            start,
            selected_day,
            timezone_name,
            zepp_data_dir=zepp_data_dir,
            night_first_day=selected_day - timedelta(days=60),
        )
    indexed = rows_by_date(rows)
    target_hours = profile.get("target_sleep_hours")
    target_hours_num = _finite_number(target_hours)
    insights: list[dict[str, Any]] = []
    for metric_key, nightly_key, label, threshold, direction in (
        ("rhr_bpm", "readiness_heart_rate", "FC de repouso", 5.0, "above"),
        ("hrv_ms", "hrv_nightly", "VFC RMSSD", -15.0, "below"),
    ):
        episode: list[tuple[date, float, float]] = []
        episodes: list[list[tuple[date, float, float]]] = []
        for offset in range(29, -1, -1):
            day = selected_day - timedelta(days=offset)
            scored = score_indicator_fn(
                metric_key,
                indexed.get(day.isoformat()),
                [
                    row
                    for row in rows
                    if (day - timedelta(days=60)).isoformat()
                    <= str(row.get("date_ref") or "")
                    < day.isoformat()
                ],
                date_ref=day,
                sleep_target_hours=target_hours,
            )
            delta = scored.get("delta_pct")
            value = scored.get("value")
            if scored.get("score") is not None and delta is not None and value is not None:
                active = delta >= threshold if direction == "above" else delta <= threshold
                if active:
                    episode.append((day, float(value), float(delta)))
                    continue
            if len(episode) >= 3:
                episodes.append(episode)
            episode = []
        if len(episode) >= 3:
            episodes.append(episode)
        emitted = False
        if episodes:
            latest_episode = max(episodes, key=lambda item: item[-1][0])
            first, last = latest_episode[0][0], latest_episode[-1][0]
            if last >= selected_day - timedelta(days=2):
                values = [item[1] for item in latest_episode]
                unit = "bpm" if metric_key == "rhr_bpm" else "ms"
                insights.append(
                    _insight(
                        f"sustained-{metric_key}",
                        "recovery",
                        "moderate",
                        first,
                        last,
                        [metric_key],
                        [{"metric": metric_key, "values": values, "unit": unit, "days": len(latest_episode)}],
                        f"Sua {label} permaneceu fora do padrão pessoal por {len(latest_episode)} dias consecutivos.",
                    )
                )
                emitted = True
        if not emitted:
            nightly_match = _nightly_sustained_episode(
                nightly_key, threshold, direction, selected_day, rows, indexed, target_hours_num
            )
            if nightly_match:
                latest_episode, method = nightly_match
                first, last = latest_episode[0][0], latest_episode[-1][0]
                values = [item[1] for item in latest_episode]
                unit = "bpm" if nightly_key == "readiness_heart_rate" else "ms"
                if nightly_key == "readiness_heart_rate":
                    nightly_label = (
                        "FC no sono"
                        if method == "zepp_sleep_window_heart_rate_mean@1"
                        else "FC em repouso acordado"
                        if method == "awake_resting"
                        else "FC estimada no sono"
                    )
                else:
                    nightly_label = "VFC noturna (RMSSD)"
                evidence_item: dict[str, Any] = {
                    "metric": nightly_key,
                    "values": values,
                    "unit": unit,
                    "days": len(latest_episode),
                }
                if method:
                    evidence_item["method"] = method
                insights.append(
                    _insight(
                        f"sustained-{nightly_key}",
                        "recovery",
                        "moderate",
                        first,
                        last,
                        [nightly_key],
                        [evidence_item],
                        f"Sua {nightly_label} permaneceu fora do padrão pessoal por {len(latest_episode)} dias consecutivos.",
                    )
                )

    sleep_deficit: dict[str, Any] = {}
    if isinstance(target_hours, (int, float)) and 4 <= target_hours <= 14:
        for window_days, minimum_days in ((7, 5), (14, 10), (30, 21)):
            eligible_days = []
            deficit = 0
            for offset in range(window_days - 1, -1, -1):
                day = selected_day - timedelta(days=offset)
                sleep, sleep_eligible, _, _ = _resolve_eligible_sleep(indexed.get(day.isoformat()))
                if sleep_eligible and isinstance(sleep, (int, float)):
                    eligible_days.append(day.isoformat())
                    deficit += max(0, int(target_hours * 60 - sleep))
            sleep_deficit[str(window_days)] = {
                "window_days": window_days,
                "target_minutes": int(target_hours * 60 * window_days),
                "observed_days": len(eligible_days),
                "eligible_dates": eligible_days,
                "required_days": minimum_days,
                "deficit_minutes": deficit if len(eligible_days) >= minimum_days else None,
                "status": "available" if len(eligible_days) >= minimum_days else "insufficient_data",
            }
        seven_day = sleep_deficit.get("7", {})
        deficit = seven_day.get("deficit_minutes")
        previous_deficit = 0
        previous_observed_days = 0
        for offset in range(7, 0, -1):
            day = selected_day - timedelta(days=offset)
            sleep, sleep_eligible, _, _ = _resolve_eligible_sleep(indexed.get(day.isoformat()))
            if sleep_eligible and isinstance(sleep, (int, float)):
                previous_observed_days += 1
                previous_deficit += max(0, int(target_hours * 60 - sleep))
        if previous_observed_days < 5:
            previous_deficit = None
        if isinstance(deficit, int) and deficit >= 120 and (previous_deficit is None or previous_deficit < 120):
            insights.append(
                _insight(
                    "sleep-deficit-7d",
                    "sleep",
                    "moderate",
                    selected_day - timedelta(days=6),
                    selected_day,
                    ["sleep_minutes"],
                    [{
                        "metric": "sleep_minutes",
                        "deficit_minutes": deficit,
                        "observed_days": seven_day["observed_days"],
                        "eligible_dates": seven_day["eligible_dates"],
                        "expected_days": 7,
                        "target_minutes_per_night": int(target_hours * 60),
                        "previous_window_deficit_minutes": previous_deficit,
                        "previous_window_observed_days": previous_observed_days,
                    }],
                    f"Seu déficit estimado de sono foi de {deficit // 60}h{deficit % 60:02d} nos últimos sete dias observados.",
                )
            )
    return {
        "date_ref": selected_day.isoformat(),
        "rule_version": "dashboard-insights@1.2.0",
        "sleep_deficit": sleep_deficit,
        "insights": insights[:limit],
    }


def build_dashboard_weekly(
    repo: LongevityRepository,
    *,
    week_of: date | None = None,
    zepp_data_dir: Path,
    local_date_fn: Callable[[dict[str, Any]], tuple[date, str]] = profile_local_date,
    load_rows_fn: Callable[..., list[dict[str, Any]]] | None = None,
    step_details_fn: Callable[[], tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]] | None = None,
    readiness_for_day_fn: Callable[..., dict[str, Any]] = readiness_for_day,
    score_indicator_fn: Callable[..., dict[str, Any]] = score_indicator,
    resolve_step_goal_fn: Callable[..., tuple[int, str]] = resolve_daily_step_goal,
) -> dict[str, Any]:
    profile = repo.get_user_profile()
    local_today, timezone_name = local_date_fn(profile)
    selected_day = week_of or local_today
    if selected_day > local_today:
        raise ValueError("A semana não pode começar no futuro.")
    monday = selected_day - timedelta(days=selected_day.weekday())
    sunday = monday + timedelta(days=6)
    end_day = min(sunday, local_today)
    previous_monday = monday - timedelta(days=7)
    previous_sunday = monday - timedelta(days=1)
    history_start = previous_monday - timedelta(days=60)
    if load_rows_fn is not None:
        rows = load_rows_fn(
            repo,
            history_start,
            end_day,
            timezone_name,
            night_first_day=previous_monday - timedelta(days=30),
        )
    else:
        rows = load_readiness_rows(
            repo,
            history_start,
            end_day,
            timezone_name,
            zepp_data_dir=zepp_data_dir,
            night_first_day=previous_monday - timedelta(days=30),
        )
    indexed = rows_by_date(rows)
    checkins = {
        item["date_ref"]: item
        for item in repo.get_daily_checkins_between(history_start.isoformat(), end_day.isoformat())
    }
    days = []
    workout_days = repo.workout_days(monday.isoformat(), end_day.isoformat())
    scores = []
    scored_days = 0
    comparison_key = None
    last_readiness = None
    step_details, _ = (
        step_details_fn() if step_details_fn is not None else load_zepp_step_details(zepp_data_dir)
    )
    previous_sleep_device = next(
        (
            device
            for offset in range(1, 8)
            if (record := indexed.get((monday - timedelta(days=offset)).isoformat()))
            and (
                record.get("sleep_minutes") is not None
                or (record.get("sleep_night") or {}).get("sleep_minutes") is not None
            )
            and (
                device := provenance_for_day(record, "sleep_minutes").get("device_id")
                or (record.get("sleep_night") or {}).get("device_id")
            )
        ),
        None,
    )
    for offset in range((end_day - monday).days + 1):
        day = monday + timedelta(days=offset)
        row = indexed.get(day.isoformat())
        readiness = readiness_for_day_fn(day, indexed, profile, checkins)
        last_readiness = readiness
        day_key = _readiness_comparison_key(readiness)
        if readiness.get("score") is not None:
            scored_days += 1
            if comparison_key is None:
                comparison_key = day_key
            if day_key == comparison_key:
                scores.append(int(readiness["score"]))
        sleep_value, sleep_eligible, sleep_quality, sleep_device = _resolve_eligible_sleep(row)
        device_changed = bool(
            sleep_device and previous_sleep_device and sleep_device != previous_sleep_device
        )
        if sleep_device:
            previous_sleep_device = sleep_device
        day_ref = day.isoformat()
        step_goal, step_goal_source = resolve_step_goal_fn(day_ref, step_details)
        step_result = score_indicator_fn(
            "steps",
            row,
            [],
            date_ref=day_ref,
            steps_target=step_goal,
            steps_target_source=step_goal_source,
        )
        step_adherence = (
            step_result["value"] >= step_goal
            if step_result.get("status") == "scored" and step_goal is not None
            else None
        )
        days.append({
            "date_ref": day_ref,
            "readiness": readiness.get("score"),
            "readiness_comparable": day_key is not None and day_key == comparison_key,
            "sleep_minutes": sleep_value,
            "sleep_eligible": sleep_eligible,
            "sleep_status": "eligible"
            if sleep_eligible
            else (
                "no_observation"
                if sleep_value is None
                else (
                    "invalid"
                    if not isinstance(sleep_value, (int, float)) or not 0 < sleep_value <= 1080
                    else sleep_quality or "quality_unknown"
                )
            ),
            "sleep_device_changed": device_changed,
            "checkin": day_ref in checkins,
            "step_adherence": step_adherence,
            "hrv_ms": row.get("hrv_ms") if row else None,
            "rhr_bpm": row.get("rhr_bpm") if row else None,
            "steps": row.get("steps") if row else None,
            "workout_count": workout_days.get(day_ref, {}).get("count", 0),
        })

    previous_scores = []
    if comparison_key is not None:
        for offset in range(7):
            previous_day = previous_monday + timedelta(days=offset)
            previous_readiness = readiness_for_day_fn(previous_day, indexed, profile, checkins)
            if (
                previous_readiness.get("score") is not None
                and _readiness_comparison_key(previous_readiness) == comparison_key
            ):
                previous_scores.append(int(previous_readiness["score"]))
    current_average = round(sum(scores) / len(scores), 1) if scores else None
    previous_average = (
        round(sum(previous_scores) / len(previous_scores), 1) if len(previous_scores) >= 4 else None
    )
    comparable_weeks = len(scores) >= 4 and previous_average is not None
    readiness_delta = round(current_average - previous_average, 1) if comparable_weeks else None

    workout_summary = repo.get_workouts_summary(
        days=None,
        start_date=monday.isoformat(),
        end_date=end_day.isoformat(),
    )
    total_workout_records = int(workout_summary.get("total_workouts") or 0)
    hevy_records = int(workout_summary.get("hevy_workouts") or 0)
    zepp_records = int(workout_summary.get("zepp_workouts") or 0)
    other_records = max(0, total_workout_records - hevy_records - zepp_records)
    source_counts = [
        {"source": source, "records": count}
        for source, count in (
            ("Hevy", hevy_records),
            ("Zepp", zepp_records),
            ("Outras fontes", other_records),
        )
        if count > 0
    ]
    sleep_values = [int(day["sleep_minutes"]) for day in days if day["sleep_eligible"]]
    sleep_average = round(sum(sleep_values) / len(sleep_values)) if sleep_values else None
    checkin_days = sum(day["checkin"] for day in days)
    step_days = sum(day["step_adherence"] is not None for day in days)
    step_met = sum(day["step_adherence"] is True for day in days)
    week_end_text = sunday.strftime("%d/%m/%Y")
    week_start_text = monday.strftime("%d/%m/%Y")
    readiness_text = (
        f"{current_average}/100 ({len(scores)} dias comparáveis)"
        if current_average is not None
        else "sem dados comparáveis"
    )
    previous_text = (
        f"{previous_average}/100 ({len(previous_scores)}/7 dias)"
        if previous_average is not None
        else f"dados comparáveis insuficientes ({len(previous_scores)}/7 dias)"
    )
    if readiness_delta is not None:
        previous_text += f"; variação {readiness_delta:+.1f} pontos"
    sleep_text = (
        f"{sleep_average // 60}h {sleep_average % 60:02d}min em {len(sleep_values)} noites elegíveis"
        if sleep_average is not None
        else "dados elegíveis insuficientes"
    )
    training_text = ", ".join(f"{item['source']}: {item['records']} registros" for item in source_counts)
    if not training_text:
        training_text = "nenhum registro no período"
    markdown_lines = [
        "# Resumo semanal de saúde",
        f"**Período:** {week_start_text} a {week_end_text} · dados até {end_day.isoformat()} ({timezone_name}) · {'semana em andamento' if end_day < sunday else 'semana fechada'}",
        "",
        "## Recuperação",
        f"- Prontidão média: {readiness_text}.",
        f"- Semana anterior: {previous_text}.",
        f"- Cobertura: {len(scores)}/{len(days)} dias pontuáveis comparáveis; {checkin_days} dias com check-in.",
        f"- Meta de passos atingida em {step_met}/{step_days} dias com medida e meta elegíveis; {len(days) - step_days} dias sem comparação.",
        "",
        "## Sono",
        f"- Média observada: {sleep_text}.",
        "- Noites ausentes ou sem qualidade elegível não entram na média.",
        "",
        "## Treinos registrados",
        f"- {training_text}.",
        "- Força pelo Hevy. Corrida, caminhada e cardio pelo relógio (Zepp). A seleção por origem antecede a contagem.",
        "",
        "## Evidências diárias",
        "| Data | Prontidão | Sono elegível | Check-in | Meta de passos |",
        "|---|---:|---|---|---|",
    ]
    for item in days:
        readiness_value = f"{item['readiness']}/100" if item["readiness"] is not None else "—"
        sleep_value = (
            f"{int(item['sleep_minutes']) // 60}h {int(item['sleep_minutes']) % 60:02d}min"
            if item["sleep_eligible"]
            else "—"
        )
        if item["readiness"] is not None and not item["readiness_comparable"]:
            readiness_value += " (fora da comparação)"
        if not item["sleep_eligible"]:
            sleep_value = _WEEKLY_SLEEP_STATUS.get(item["sleep_status"], "qualidade não elegível")
        if item["sleep_device_changed"]:
            sleep_value += " · troca de dispositivo registrada"
        adherence = {True: "atingida", False: "abaixo da meta", None: "indisponível"}[item["step_adherence"]]
        checkin = "registrado" if item["checkin"] else "sem registro"
        markdown_lines.append(
            f"| {item['date_ref']} | {readiness_value} | {sleep_value} | {checkin} | {adherence} |"
        )
    if last_readiness:
        markdown_lines.extend(["", "## Orientação informativa", f"{last_readiness['primary_action']}"])
    markdown_lines.extend([
        "",
        "> A prontidão é uma pontuação interna experimental e não é escala clínica. Este relatório descreve dados observados e não comprova causalidade nem substitui avaliação profissional.",
    ])
    return {
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "as_of": end_day.isoformat(),
        "timezone": timezone_name,
        "in_progress": end_day < sunday,
        "coverage": {
            "days_with_readiness": len(scores),
            "scored_days": scored_days,
            "days_elapsed": len(days),
            "comparable_method": comparison_key is not None,
        },
        "average_readiness": current_average,
        "previous_week": {
            "week_start": previous_monday.isoformat(),
            "week_end": previous_sunday.isoformat(),
            "average_readiness": previous_average,
            "comparable_days": len(previous_scores),
            "delta": readiness_delta,
            "comparable": comparable_weeks,
        },
        "days": days,
        "training": {
            "session_count": total_workout_records,
            "record_count": total_workout_records,
            "sources": [item["source"] for item in source_counts],
            "source_counts": source_counts,
            "deduplication": "source_by_modality",
        },
        "checkin_days": checkin_days,
        "step_adherence": {"eligible_days": step_days, "days_meeting_goal": step_met},
        "report_markdown": "\n".join(markdown_lines),
    }
