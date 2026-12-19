"""Derive comparable sleep and physiology observations from retained Zepp data."""
from __future__ import annotations

from bisect import bisect_left
from datetime import datetime
import json
import math
import re
from statistics import mean, median
from typing import Any
from zoneinfo import ZoneInfo


MIN_NIGHT_COVERAGE = 70
MAX_NIGHT_GAP_MIN = 60
BUCKET_MINUTES = 5


def _json_object(raw: Any) -> dict:
    try:
        value = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def instant(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo is not None else None


def _number(value: Any) -> float | None:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        return None
    return float(value)


def zepp_rmssd_device(raw: Any) -> str | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    token = raw.strip()
    # Zepp HRVRMSSD wraps the device token with the sample count of the packet.
    match = re.fullmatch(r"[1-9]\d*,([0-9a-fA-F]{12,16})", token)
    return match[1].upper() if match else token


def select_zepp_rmssd(samples: Any) -> list[tuple]:
    """Select one device stream and remove duplicate instants before averaging."""
    groups: dict[str | None, dict[float, set[float]]] = {}
    originals: dict[tuple[str | None, float], tuple] = {}
    for sample in samples if isinstance(samples, list) else []:
        if not isinstance(sample, (tuple, list)) or len(sample) < 2:
            continue
        stamp, value = instant(str(sample[0])), _number(sample[1])
        if stamp is None or value is None or value <= 0:
            continue
        device = zepp_rmssd_device(sample[2] if len(sample) > 2 else None)
        time = stamp.timestamp()
        groups.setdefault(device, {}).setdefault(time, set()).add(value)
        originals[(device, time)] = (sample[0], value, device)
    valid = {device: times for device, times in groups.items()
             if all(len(values) == 1 for values in times.values())}
    if not valid:
        return []
    device, times = max(valid.items(), key=lambda item: (item[0] is not None, len(item[1]), item[0] or ""))
    return [originals[(device, time)] for time in sorted(times)]


def _minutes(raw: dict, key: str) -> float | None:
    value = _number(raw.get(key))
    return value if value is not None and 0 <= value <= 1080 else None


def _long_awakenings(stages: Any, start: datetime, end: datetime, awake: float | None) -> int | None:
    if awake is None or not isinstance(stages, list) or not stages:
        return None
    boundaries = []
    for item in stages:
        if not isinstance(item, dict) or item.get("stage") not in {"awake", "light", "deep", "rem"}:
            return None
        left, right = instant(item.get("start_time")), instant(item.get("end_time"))
        if left is None or right is None or not start <= left < right <= end:
            return None
        boundaries.append((left, right, item["stage"]))
    cursor = start
    awake_blocks = []
    asleep = False
    for left, right, phase in sorted(boundaries):
        if left != cursor:
            return None
        cursor = right
        if phase == "awake":
            if not asleep or right == end:
                return None
            if awake_blocks and awake_blocks[-1][1] == left:
                awake_blocks[-1] = (awake_blocks[-1][0], right)
            else:
                awake_blocks.append((left, right))
        else:
            asleep = True
    durations = [(right.timestamp() - left.timestamp()) / 60 for left, right in awake_blocks]
    if cursor != end or abs(sum(durations) - awake) > 1:
        return None
    return sum(minutes > 5 for minutes in durations)


def sleep_nights(events: list[dict], zone: ZoneInfo, first: str, last: str) -> dict[str, dict]:
    candidates: dict[str, list[dict]] = {}
    for event in events:
        raw = _json_object(event.get("normalized_json"))
        start, end = instant(raw.get("start_time")), instant(raw.get("end_time"))
        if start is None or end is None:
            continue
        local_start, local_end = start.astimezone(zone), end.astimezone(zone)
        key = local_end.date().isoformat()
        span = (end.timestamp() - start.timestamp()) / 60
        if not first <= key <= last or not 30 <= span <= 1080:
            continue
        mins = raw.get("minutes")
        if not isinstance(mins, dict):
            continue
        deep, light, rem, awake = (_minutes(mins, key) for key in ("deep", "light", "rem", "awake"))
        sleep = sum((deep, light, rem)) if None not in (deep, light, rem) else None
        if sleep is not None and (sleep < 30 or sleep > span + 5):
            continue
        if awake is not None and (awake > span or (sleep is not None and abs(sleep + awake - span) > 5)):
            awake = None
        candidates.setdefault(key, []).append({
            "id": event.get("id"), "source": "Zepp", "device_id": event.get("device_id"),
            "start": start, "end": end,
            "start_local": local_start.isoformat(), "end_local": local_end.isoformat(),
            "sleep_minutes": sleep, "deep_minutes": deep, "light_minutes": light, "rem_minutes": rem, "waso_minutes": awake,
            "episode_minutes": span, "awakenings": _minutes(raw, "awakenings"),
            "long_awakenings": _long_awakenings(raw.get("stages"), start, end, awake),
            "latency_minutes": _minutes(raw, "sleep_latency_min"),
            "efficiency_pct": _number(raw.get("sleep_efficiency_pct")),
            "zepp_score": _number(raw.get("sleep_score")),
        })
    return {
        key: max(items, key=lambda item: (item["sleep_minutes"] or 0, item["episode_minutes"], item["start"], item["id"] or ""))
        for key, items in candidates.items()
    }


def add_night_series(nights: dict[str, dict], rows: list[dict], *, rmssd: bool) -> None:
    method = "zepp_rmssd_window_median@1" if rmssd else "zepp_sleep_window_heart_rate_mean@1"
    name = "rmssd" if rmssd else "heart_rate"
    samples = []
    for row in rows:
        stamp = instant(row.get("start_time"))
        if stamp is None:
            continue
        raw = _json_object(row.get("raw_json"))
        raw_device = raw.get("device_id")
        device = zepp_rmssd_device(raw_device) if rmssd else raw_device
        samples.append((stamp.timestamp(), device if isinstance(device, str) and device else None, _number(row.get("value"))))
    samples.sort(key=lambda item: item[0])
    times = [t for t, _, _ in samples]
    for night in nights.values():
        start, end = night["start"].timestamp(), night["end"].timestamp()
        observed = samples[bisect_left(times, start):bisect_left(times, end)]
        observation = {"method": method, "source": "Zepp", "signal_quality": "unknown"}
        night[name] = observation
        if not observed:
            observation["status"] = "missing"
            continue
        unique: dict[float, set[float]] = {}
        for stamp, _, value in observed:
            if value is not None and (value > 0 if rmssd else 25 <= value <= 250):
                unique.setdefault(stamp, set()).add(value)
        if not unique or any(len(values) > 1 for values in unique.values()):
            observation["status"] = "invalid"
            continue
        valid_times = list(unique)
        bucket_seconds = BUCKET_MINUTES * 60
        buckets = {int((stamp - start) // bucket_seconds) for stamp in valid_times}
        bucket_count = math.ceil((end - start) / bucket_seconds)
        coverage = 100 * len(buckets) / bucket_count
        boundaries = [start, *valid_times, end]
        max_gap = max(right - left for left, right in zip(boundaries, boundaries[1:])) / 60
        values = [next(iter(value)) for value in unique.values()]
        devices = {device for _, device, _ in observed}
        observation.update({
            "value": median(values) if rmssd else mean(values),
            "coverage_pct": round(coverage, 1), "max_gap_minutes": round(max_gap, 1),
            "sample_count": len(unique),
        })
        if None in devices:
            observation["status"] = "coverage_unknown"
            continue
        if len(devices) != 1:
            observation["status"] = "invalid"
            observation.pop("value", None)
            continue
        observation.update({
            "device_id": next(iter(devices)), "status": (
                "eligible" if coverage >= MIN_NIGHT_COVERAGE and max_gap <= MAX_NIGHT_GAP_MIN else "insufficient_coverage"
            ),
        })
