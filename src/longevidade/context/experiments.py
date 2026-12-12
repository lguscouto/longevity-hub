"""Read the same experiment evidence for the API and the consultation reports."""

from __future__ import annotations

from datetime import date
import json

from longevidade.algorithms.n_of_1 import analyze_n_of_1, is_observation
from longevidade.db.repository import LongevityRepository


DETAILS_PREFIX = "n_of_1_details_v1:"
DETAIL_FIELDS = ("notes", "adherence", "simultaneous_changes")
PERIODS = ("control", "treatment")
UNKNOWN_ORIGIN = "Há observações com fonte ou método sem registro."


def pack_experiment_notes(data: dict) -> str | None:
    if data.get("adherence") or data.get("simultaneous_changes"):
        return DETAILS_PREFIX + json.dumps({key: data.get(key) for key in DETAIL_FIELDS}, ensure_ascii=False)
    return data.get("notes")


def experiment_details(experiment: dict) -> dict:
    notes = experiment.get("notes")
    if isinstance(notes, str) and notes.startswith(DETAILS_PREFIX):
        try:
            details = json.loads(notes.removeprefix(DETAILS_PREFIX))
        except ValueError:
            details = None
        if isinstance(details, dict):
            return {key: details.get(key) for key in DETAIL_FIELDS}
    return {"notes": notes, "adherence": None, "simultaneous_changes": None}


def experiment_bounds(experiment: dict) -> dict[str, tuple[date, date]]:
    try:
        bounds = {
            period: (date.fromisoformat(experiment[f"{period}_start"]), date.fromisoformat(experiment[f"{period}_end"]))
            for period in PERIODS
        }
    except (KeyError, TypeError, ValueError):
        return {}
    if any(start > end for start, end in bounds.values()):
        return {}
    if max(start for start, _ in bounds.values()) <= min(end for _, end in bounds.values()):
        return {}
    return bounds


def evaluate_experiment(repo: LongevityRepository, experiment: dict, today: date) -> tuple[dict, dict]:
    """Read elapsed civil days. Empty dates are represented by coverage, never filled."""
    bounds = experiment_bounds(experiment)
    days: dict[str, int | None] = dict.fromkeys(PERIODS)
    rows = {period: [] for period in PERIODS}
    quality = {}
    if bounds:
        with repo._get_connection() as conn:
            conn.execute("BEGIN")
            for period, (start, end) in bounds.items():
                last = min(today, end)
                days[period] = max(0, (last - start).days + 1)
                if days[period]:
                    rows[period] = repo.get_daily_metrics_between(start.isoformat(), last.isoformat(), connection=conn)
            quality = repo.get_daily_metric_quality_map(
                [row["date_ref"] for records in rows.values() for row in records], connection=conn,
            )

    metric = experiment.get("metric_key")
    incompatible = False
    unknown_origin = 0
    identities = {key: set() for key in ("source", "method", "device_id")}
    series: dict[str, list[dict]] = {period: [] for period in PERIODS}
    coverage = {}
    for period, observations in series.items():
        excluded = 0
        for row in rows[period]:
            value = row.get(metric)
            if value is None:
                continue
            day = row["date_ref"]
            entry = quality.get(day, {}).get(metric, {})
            if not is_observation(value) or entry.get("quality_status") in {"invalid", "unavailable"}:
                excluded += 1
                continue
            source = entry.get("source")
            method = entry.get("method") or (row.get("hrv_method") if metric == "hrv_ms" else None)
            if not source or not method:
                unknown_origin += 1
            for key, part in (("source", source), ("method", method), ("device_id", entry.get("device_id"))):
                if part:
                    identities[key].add(str(part).strip().casefold())
            observations.append({"date_ref": day, "value": value, "source": source, "method": method})
            incompatible |= entry.get("quality_status") == "low"
        elapsed = days[period]
        count = len(observations)
        missing = elapsed - count - excluded if elapsed is not None else None
        coverage.update({
            f"{period}_observations": count,
            f"{period}_missing": missing,
            f"{period}_excluded": excluded,
            f"{period}_elapsed_days": elapsed,
            f"{period}_coverage_pct": round(count / elapsed * 100, 1) if elapsed else None,
            f"{period}_series": observations,
        })
        incompatible |= excluded > 0

    reason = None
    if not bounds:
        reason = "invalid_periods"
    elif incompatible or any(len(values) > 1 for values in identities.values()):
        reason = "incompatible_observations"
    stats = analyze_n_of_1(
        [point["value"] for point in series["control"]],
        [point["value"] for point in series["treatment"]],
        blocked_reason=reason,
    )
    coverage["unknown_origin_observations"] = unknown_origin
    return stats, coverage
