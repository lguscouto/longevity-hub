"""Selection and immutable identity for prospective daily observations."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from typing import Any


OBSERVATION_PROVIDER = "daily_projection"
OBSERVATION_PREFIX = "daily-observation:"
BODY_MEASUREMENTS = {"weight_kg", "body_fat_pct", "systolic_bp", "diastolic_bp", "bmi", "waist_cm"}
COMPANIONS = {
    "hrv_method": "hrv_ms", "hrv_source": "hrv_ms",
    "vo2_max_measured_at": "vo2_max", "vo2_max_modality": "vo2_max",
    "sleep_start": "sleep_minutes", "sleep_end": "sleep_minutes",
}
SLEEP_SESSION_FIELDS = frozenset({
    "sleep_minutes", "sleep_deep_min", "sleep_light_min", "sleep_rem_min", "sleep_awake_min",
    "sleep_start", "sleep_end", "sleep_score", "sleep_awakenings", "sleep_time_in_bed_min",
    "sleep_latency_min", "sleep_lingering_min", "sleep_efficiency_pct",
})


def measurement_time(value: object) -> str | None:
    """Return UTC for a real instant, leaving civil dates and times as civil."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")


def observation_rank(metric: str, item: dict[str, Any]) -> tuple[int, int, int, str, str]:
    source = str(item.get("source") or "").casefold()
    method = str(item.get("method") or "").casefold()
    if metric in BODY_MEASUREMENTS:
        priority = {"googlehealthapi": 30, "zepp": 20}
    else:
        priority = {"zepp": 30, "googlehealthapi": 20}
    method_priority = (
        int("daily_rollup" in method or method == "rmssd_mean")
        - int("sleep_summary" in method or "fallback" in method)
    )
    trustworthy = item.get("quality_status") not in {"invalid", "low", "unavailable"}
    source_priority = 10 if method == "google_health_file_import" else priority.get(source, 10)
    return (
        int(trustworthy) * 50 + source_priority, method_priority, int(item.get("sample_count") or 0),
        measurement_time(item.get("measured_at")) or "",
        str(item.get("original_reference") or ""),
    )


def build_observation(day: str, metric: str, value: Any, quality: dict[str, Any], companion: dict[str, Any]) -> dict:
    original = {
        "date_ref": day, "metric_key": metric, "value": value, "companion_fields": companion,
        "source": quality.get("source"), "method": quality.get("method"), "device_id": quality.get("device_id"),
        "measured_at": measurement_time(quality.get("measured_at")),
        "source_points": sorted(set(quality.get("raw_ids") or ())),
        "source_reference": quality.get("original_reference"), "parser_version": quality.get("parser_version"),
        "coverage_pct": quality.get("coverage_pct"), "sample_count": quality.get("sample_count"),
        "quality_status": quality.get("quality_status"), "warnings": quality.get("warnings") or [],
    }
    # Snapshot filenames/checksums can change when another day is refreshed.
    # Keep the reference as evidence but do not let it create duplicate observations.
    identity = {key: val for key, val in original.items() if key not in {"source_reference", "warnings"}}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "id": OBSERVATION_PREFIX + digest, "provider": OBSERVATION_PROVIDER, "data_type": metric,
        "source": original["source"], "start_time": original["measured_at"] or day,
        "recorded_at": quality.get("observed_at"), "value": value if isinstance(value, (int, float)) else None,
        "raw_json": json.dumps(original, sort_keys=True, default=str),
    }
