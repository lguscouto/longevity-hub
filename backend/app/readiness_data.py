from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from backend.app.config import ZEPP_DATA_DIR
from integrations.zepp.scripts.health_metrics import read_resting_heart_rate_methods
from longevidade.db.repository import LongevityRepository
from longevidade.metrics.nightly_observations import add_night_series, sleep_nights
from longevidade.metrics.nightly_scoring import build_nightly_readiness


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
        metric, history, checkins.get(key), date_ref=day, sleep_target_hours=profile.get("target_sleep_hours"),
        adult_age=adult_age,
    )
    for metric_key, indicator in readiness["indicators"].items():
        provenance = indicator.get("metric_provenance") or provenance_for_day(metric, metric_key)
        indicator["metric_provenance"] = provenance
        indicator["source"] = indicator.get("source") or provenance.get("source")
        indicator["method"] = indicator.get("method") or provenance.get("method")
    return readiness


def attach_provenance(
    repo: LongevityRepository,
    rows: list[dict[str, Any]],
    *,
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
        actual_methods = read_resting_heart_rate_methods(ZEPP_DATA_DIR, list(legacy_rhr))
        for day, (value, method) in actual_methods.items():
            stored_value, provenance = legacy_rhr[day]
            if value == stored_value:
                # The legacy hash tracks the import; the retained stream corroborates the method.
                provenance["method"] = method
                provenance["method_evidence"] = "retained_zepp_snapshot"
    return enriched


def load_readiness_rows(
    repo: LongevityRepository, first_day: date, last_day: date, timezone_name: str,
    *, night_first_day: date | None = None,
) -> list[dict[str, Any]]:
    first, last = first_day.isoformat(), last_day.isoformat()
    rows = attach_provenance(repo, repo.get_daily_metrics_between(first, last))
    index = {row["date_ref"]: row for row in rows}
    # Civil rows and granular night observations have different lookback needs.
    # Keep the caller's daily-history range intact, but fetch only the nights
    # required by its score/baseline comparisons.
    night_first = max(first_day, night_first_day or first_day)
    if night_first > last_day:
        return list(index.values())

    # Event columns are indexed by their stored instant, while date_ref is
    # assigned after parsing the episode in the profile timezone. Keep two days
    # of margin so timezone boundaries cannot hide a night at either edge.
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
