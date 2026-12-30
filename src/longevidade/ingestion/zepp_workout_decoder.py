"""Conservative decoder for Zepp workout-detail deltas.

The raw detail remains stored with the event and in its hashed snapshot. This
module only adds fields whose units/layout have a stable, documented encoding.
Unknown fields are intentionally left untouched in the raw payload.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from longevidade.ingestion.zepp_strength_catalog import (
    load_cached_strength_catalog,
    resolve_strength_action,
)


MAX_ACTIVITY_SECONDS = 48 * 60 * 60
MAX_ROUTE_POINTS = 20_000
MAX_API_CURVE_POINTS = 2_000


def _as_int(value: Any) -> int | None:
    try:
        if isinstance(value, bool):
            return None
        return int(str(value).strip())
    except (TypeError, ValueError, OverflowError):
        return None


def _as_float(value: Any) -> float | None:
    try:
        if isinstance(value, bool):
            return None
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _rows(value: Any) -> list[str]:
    return [part.strip() for part in value.split(";") if part.strip()] if isinstance(value, str) else []


def _timestamp(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _track_id(value: Any) -> int | None:
    number = _as_float(value)
    if number is None or number <= 0:
        return None
    result = int(number / 1000 if number > 100_000_000_000 else number)
    return result if result > 0 else None


def _detail_data(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    data = raw.get("data")
    return data if isinstance(data, dict) else raw


def _delta_value_points(
    raw: Any,
    start_ts: int,
    *,
    value_parser: Callable[[str], float | None] = _as_float,
    cumulative: bool = False,
    allow_empty_delta: bool = False,
    max_points: int = 100_000,
) -> list[dict[str, Any]]:
    """Read ``delta,value;...`` rows without guessing at malformed fields."""
    cursor = start_ts
    total = 0.0
    output: list[dict[str, Any]] = []
    for index, row in enumerate(_rows(raw)):
        bits = row.split(",", 1)
        raw_delta = bits[0].strip()
        raw_value = bits[1].strip() if len(bits) == 2 else ""
        delta = 1 if not raw_delta and allow_empty_delta else _as_int(raw_delta)
        sample = value_parser(raw_value)
        if delta is None or sample is None:
            continue
        if delta < 0:
            # The first negative HR delta is a value baseline immediately
            # before the activity; it contributes to the cumulative reading.
            if cumulative and index == 0:
                total += sample
            continue
        cursor += delta
        value = total + sample if cumulative else sample
        if cumulative:
            total = value
        output.append({"timestamp": _timestamp(cursor), "value": value})
        if len(output) >= max_points:
            break
    return output


def _gait_points(raw: Any, start_ts: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cursor = start_ts
    cadence: list[dict[str, Any]] = []
    stride: list[dict[str, Any]] = []
    for row in _rows(raw):
        cols = row.split(",")
        if len(cols) < 4:
            continue
        delta, _steps, stride_raw, cadence_raw = (_as_int(col) for col in cols[:4])
        if delta is None or stride_raw is None or cadence_raw is None:
            continue
        cursor += max(0, delta)
        stamp = _timestamp(cursor)
        if 0 < cadence_raw <= 500:
            cadence.append({"timestamp": stamp, "value": float(cadence_raw)})
        if 0 < stride_raw <= 5_000:
            stride.append({"timestamp": stamp, "value": float(stride_raw)})
        if len(cadence) >= 100_000 and len(stride) >= 100_000:
            break
    return cadence, stride


def _distance_points(raw: Any, start_ts: int) -> list[dict[str, Any]]:
    cursor = start_ts
    previous: tuple[int, float] = (start_ts, 0.0)
    points: list[dict[str, Any]] = []
    for row in _rows(raw):
        bits = row.split(",", 1)
        if len(bits) != 2:
            continue
        delta = _as_int(bits[0])
        cm = _as_float(bits[1])
        if delta is None or cm is None or delta < 0:
            continue
        cursor += delta
        metres = cm / 100.0
        elapsed = max(1, cursor - previous[0])
        if metres < previous[1] or metres - previous[1] > 200 * elapsed:
            continue
        points.append({"timestamp": _timestamp(cursor), "value": metres})
        previous = (cursor, metres)
        if len(points) >= 100_000:
            break
    return points


def _route_points(data: dict[str, Any], start_ts: int) -> tuple[list[dict[str, Any]], int]:
    time_deltas = [_as_int(item) for item in _rows(data.get("time"))]
    coords: list[tuple[int | None, int | None]] = []
    for row in _rows(data.get("longitude_latitude")):
        bits = row.split(",")
        coords.append((_as_int(bits[0]) if bits else None, _as_int(bits[1]) if len(bits) > 1 else None))
    altitude = [_as_int(item) for item in _rows(data.get("altitude"))]
    count = min(len(time_deltas), len(coords), MAX_ROUTE_POINTS)
    if count == 0:
        return [], 0
    cursor = start_ts
    lat = lon = 0
    route: list[dict[str, Any]] = []
    dropped = 0
    for index in range(count):
        dt = time_deltas[index]
        lat_delta, lon_delta = coords[index]
        if dt is None or lat_delta is None or lon_delta is None:
            dropped = count - index
            break
        cursor += max(0, dt)
        lat += lat_delta
        lon += lon_delta
        latitude = lat / 100_000_000
        longitude = lon / 100_000_000
        if abs(latitude) > 90 or abs(longitude) > 180:
            dropped = count - index
            break
        item: dict[str, Any] = {"timestamp": _timestamp(cursor), "latitude": latitude, "longitude": longitude}
        alt = altitude[index] if index < len(altitude) else None
        if alt is not None and -100_000 <= alt <= 1_000_000:
            item["altitude_m"] = alt / 100
        route.append(item)
    return route, dropped


def _lap_rows(raw: Any, start_ts: int, summary_distance_m: float | None, duration: float | None) -> list[dict[str, Any]]:
    rows = _rows(raw)
    if not rows:
        return []
    output: list[dict[str, Any]] = []
    previous_elapsed = 0
    for position, row in enumerate(rows):
        cols = row.split(",")
        if len(cols) < 6:
            return []
        index = _as_int(cols[0])
        distance = _as_float(cols[2])
        avg_hr = _as_int(cols[4])
        elapsed = _as_int(cols[5])
        if (index != position or distance is None or distance < 0 or avg_hr is None
                or not 0 <= avg_hr <= 250 or elapsed is None or elapsed < previous_elapsed
                or elapsed > MAX_ACTIVITY_SECONDS):
            return []
        start = start_ts + previous_elapsed
        end = start_ts + elapsed
        output.append({"index": position + 1, "start_time": _timestamp(start), "end_time": _timestamp(end),
                       "distance_m": distance, "duration_seconds": elapsed - previous_elapsed,
                       "avg_hr": avg_hr or None, "max_hr": None})
        previous_elapsed = elapsed
    total_distance = sum(item["distance_m"] for item in output)
    if summary_distance_m and summary_distance_m > 0 and abs(total_distance - summary_distance_m) / summary_distance_m > 0.05:
        return []
    if duration and duration > 0 and abs(previous_elapsed - duration) / duration > 0.05:
        return []
    return output


def _non_empty_strength_marker(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, str):
        trimmed = value.strip()
        return bool(trimmed) and trimmed not in ("[]", "null")
    return False


def _strength_sets(
    data: dict[str, Any],
    sport_code: Any,
    *,
    data_dir: Path | str | None = None,
) -> list[dict[str, Any]]:
    rows = _rows(data.get("lap"))
    if not rows:
        return []
    marker = bool(
        _non_empty_strength_marker(data.get("strengthAssess"))
        or _non_empty_strength_marker(data.get("strengthSets"))
        or _as_int(data.get("type")) == 52
        or _as_int(sport_code) == 52
    )
    if not marker:
        return []

    dynamic_catalog = load_cached_strength_catalog(data_dir)
    sets: list[dict[str, Any]] = []
    for row in rows:
        cols = row.split(",")
        if len(cols) < 29:
            return []
        index = _as_int(cols[0])
        if index is None or index < 0:
            return []
        seconds = _as_int(cols[1])
        avg_hr = _as_int(cols[4])
        calories_kcal = _as_float(cols[15])
        weight_cell = _as_float(cols[21])
        reps_raw = _as_int(cols[22])
        unit_raw = _as_int(cols[23])
        action_raw = _as_int(cols[28])
        duration_ms_raw = _as_int(cols[43]) if len(cols) >= 44 else None

        action_code = action_raw if (action_raw is not None and 0 <= action_raw <= 100_000) else None
        reps = reps_raw if (reps_raw is not None and 0 <= reps_raw <= 10_000) else 0
        weight_raw = weight_cell if (weight_cell is not None and 0 < weight_cell <= 2_000) else None

        # Linhas de descanso (sem ação / ação 0, 0 reps e sem carga) não entram como séries executadas.
        if action_code in (None, 0) and reps == 0 and weight_raw is None:
            continue

        resolved_action_code = action_code if action_code is not None else -1
        action_info = resolve_strength_action(resolved_action_code, dynamic_catalog)
        if weight_raw is not None:
            weight_unit = "lb" if unit_raw == 1 else "kg"
            weight_kg = round((weight_raw * 0.45359237) if unit_raw == 1 else weight_raw, 3)
            weight_value = round(weight_raw, 2)
        else:
            weight_unit = "kg"
            weight_kg = None
            weight_value = None

        if duration_ms_raw is not None and 0 < duration_ms_raw <= 3_600_000:
            duration_ms = duration_ms_raw
        elif seconds is not None and 0 < seconds <= 3_600:
            duration_ms = seconds * 1000
        else:
            duration_ms = None

        sets.append({
            "set_index": len(sets) + 1,
            "action_code": resolved_action_code,
            "exercise_key": action_info["exercise_key"],
            "action_name_pt": action_info["action_name_pt"],
            "muscle_group": action_info["muscle_group"],
            "muscle_group_pt": action_info["muscle_group_pt"],
            "reps": reps,
            "weight_value": weight_value,
            "weight_unit": weight_unit,
            "weight_kg": weight_kg,
            "duration_ms": duration_ms,
            "avg_hr": avg_hr if avg_hr and 1 <= avg_hr <= 250 else None,
            "calories_kcal": round(calories_kcal, 2) if calories_kcal is not None and 0 <= calories_kcal <= 5_000 else None,
        })
    return sets


def decode_zepp_heart_zones(packed: Any) -> dict[str, Any] | None:
    """Decodifica `heart_range` (`segundos,bpm_max;...`) em distribuição percentual por zona."""
    if not isinstance(packed, str) or not packed.strip():
        return None
    pairs: list[tuple[int, int]] = []
    for chunk in packed.strip().rstrip(";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split(",")
        if len(parts) != 2:
            return None
        seconds_raw = _as_float(parts[0])
        upper_raw = _as_float(parts[1])
        if seconds_raw is None or upper_raw is None or seconds_raw < 0 or upper_raw <= 0:
            return None
        pairs.append((int(round(seconds_raw)), int(round(upper_raw))))
    if not pairs:
        return None
    total = sum(seconds for seconds, _ in pairs)
    if total <= 0:
        return None

    has_below_z1 = len(pairs) == 6
    zones: list[dict[str, Any]] = []
    lower = 0
    for idx, (seconds, upper) in enumerate(pairs):
        if has_below_z1:
            zone_number = idx
            zone_label = "Abaixo de Z1" if idx == 0 else f"Zona {idx}"
        else:
            zone_number = idx + 1
            zone_label = f"Zona {idx + 1}"
        zones.append({
            "zone_index": idx + 1,
            "zone_number": zone_number,
            "zone_label": zone_label,
            "lower_bpm": lower,
            "upper_bpm": upper,
            "seconds": seconds,
            "percent": round(seconds / total * 100.0, 1),
        })
        lower = upper
    return {
        "total_seconds": total,
        "zone_count": len(zones),
        "zones": zones,
    }


def parse_strength_training_groups(raw_workout: Any) -> list[dict[str, int]]:
    """Extrai `strength_training_group` apenas de sessões de força (`type == 52`)."""
    if not isinstance(raw_workout, dict):
        return []
    if _as_int(raw_workout.get("type")) != 52:
        return []
    raw_groups = raw_workout.get("strength_training_group")
    if isinstance(raw_groups, str):
        trimmed = raw_groups.strip()
        if not trimmed:
            return []
        try:
            import json
            raw_groups = json.loads(trimmed)
        except ValueError:
            return []
    if not isinstance(raw_groups, list):
        return []
    groups: list[dict[str, int]] = []
    for entry in raw_groups:
        if not isinstance(entry, dict):
            continue
        code = _as_int(entry.get("actionType") if "actionType" in entry else entry.get("action_type"))
        if code is None or not 0 <= code <= 100_000:
            continue
        reps_raw = _as_int(entry.get("count") if "count" in entry else entry.get("reps"))
        reps = max(0, reps_raw) if reps_raw is not None else 0
        groups.append({"action_code": code, "reps": reps})
    return groups


def _lcs_by_action(lap_sets: list[dict[str, Any]], history_groups: list[dict[str, int]]) -> list[int | None]:
    n, m = len(history_groups), len(lap_sets)
    if n == 0 or m == 0:
        return [None] * n
    if n * m > 1_000_000:
        matched: list[int | None] = []
        cursor = 0
        for entry in history_groups:
            found = None
            for idx in range(cursor, m):
                if lap_sets[idx].get("action_code") == entry["action_code"]:
                    found = idx
                    cursor = idx + 1
                    break
            matched.append(found)
        return matched

    table = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        code_i = history_groups[i]["action_code"]
        row_next = table[i + 1]
        row_cur = table[i]
        for j in range(m - 1, -1, -1):
            if code_i == lap_sets[j].get("action_code"):
                row_cur[j] = row_next[j + 1] + 1
            else:
                row_cur[j] = row_next[j] if row_next[j] >= row_cur[j + 1] else row_cur[j + 1]

    matched = [None] * n
    i = j = 0
    while i < n and j < m:
        if history_groups[i]["action_code"] == lap_sets[j].get("action_code"):
            matched[i] = j
            i += 1
            j += 1
        elif table[i + 1][j] >= table[i][j + 1]:
            i += 1
        else:
            j += 1
    return matched


def reconcile_strength_sets_lcs(
    lap_sets: list[dict[str, Any]],
    history_groups: list[dict[str, int]],
    *,
    dynamic_catalog: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Reconcilia séries detalhadas de `detail.lap` com edições de `strength_training_group` via LCS."""
    if not history_groups:
        return [dict(item) for item in lap_sets]

    if len(lap_sets) == len(history_groups) and (
        all((item.get("action_code") or 0) == 0 for item in lap_sets)
        or all(item.get("action_code") == grp["action_code"] for item, grp in zip(lap_sets, history_groups))
    ):
        matches: list[int | None] = list(range(len(history_groups)))
    else:
        matches = _lcs_by_action(lap_sets, history_groups)

    reconciled: list[dict[str, Any]] = []
    for pos, (entry, lap_idx) in enumerate(zip(history_groups, matches)):
        base_set = dict(lap_sets[lap_idx]) if lap_idx is not None else {}
        action_code = entry["action_code"]
        action_info = resolve_strength_action(action_code, dynamic_catalog)
        reconciled.append({
            "set_index": pos + 1,
            "action_code": action_code,
            "exercise_key": action_info["exercise_key"],
            "action_name_pt": action_info["action_name_pt"],
            "muscle_group": action_info["muscle_group"],
            "muscle_group_pt": action_info["muscle_group_pt"],
            "reps": max(0, entry["reps"]),
            "weight_value": base_set.get("weight_value"),
            "weight_unit": base_set.get("weight_unit", "kg"),
            "weight_kg": base_set.get("weight_kg"),
            "duration_ms": base_set.get("duration_ms"),
            "avg_hr": base_set.get("avg_hr"),
            "calories_kcal": base_set.get("calories_kcal"),
        })
    return reconciled


def _aggregate_strength_exercise_groups(
    sets: list[dict[str, Any]],
    *,
    dynamic_catalog: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    by_code: dict[int, dict[str, Any]] = {}
    for item in sets:
        code = int(item.get("action_code") or 0)
        reps = max(0, int(item.get("reps") or 0))
        weight_kg = _as_float(item.get("weight_kg"))
        volume = (reps * weight_kg) if (reps > 0 and weight_kg is not None and weight_kg > 0) else 0.0
        group = by_code.get(code)
        if group is None:
            info = resolve_strength_action(code, dynamic_catalog)
            group = {
                "action_code": code,
                "exercise_key": item.get("exercise_key") or info["exercise_key"],
                "action_name_pt": item.get("action_name_pt") or info["action_name_pt"],
                "muscle_group": item.get("muscle_group") or info["muscle_group"],
                "muscle_group_pt": item.get("muscle_group_pt") or info["muscle_group_pt"],
                "sets": 0,
                "total_reps": 0,
                "volume_kg": 0.0,
                "has_weighted": False,
                "max_weight_kg": None,
            }
            by_code[code] = group
            groups.append(group)
        group["sets"] += 1
        group["total_reps"] += reps
        if weight_kg is not None and weight_kg > 0:
            group["has_weighted"] = True
            group["volume_kg"] += volume
            if group["max_weight_kg"] is None or weight_kg > group["max_weight_kg"]:
                group["max_weight_kg"] = round(weight_kg, 2)
    for group in groups:
        has_weighted = group.pop("has_weighted")
        group["volume_kg"] = round(group["volume_kg"], 2) if has_weighted else None
    return groups


def decode_zepp_strength_workout(
    raw_workout: Any,
    decoded_detail: dict[str, Any] | None = None,
    *,
    data_dir: Path | str | None = None,
) -> dict[str, Any] | None:
    """Consolida séries e exercícios de musculação Zepp (`strength_training_group` + `detail.lap`)."""
    raw_dict = raw_workout if isinstance(raw_workout, dict) else {}
    is_strength_type = _as_int(raw_dict.get("type")) == 52
    history_groups = parse_strength_training_groups(raw_dict)

    lap_sets: list[dict[str, Any]] = []
    if isinstance(decoded_detail, dict) and isinstance(decoded_detail.get("strength_sets"), list):
        lap_sets = [item for item in decoded_detail["strength_sets"] if isinstance(item, dict)]
    if not lap_sets and isinstance(raw_dict.get("detail"), dict):
        lap_sets = _strength_sets(_detail_data(raw_dict["detail"]), raw_dict.get("type"), data_dir=data_dir)

    if not is_strength_type and not lap_sets:
        return None

    dynamic_catalog = load_cached_strength_catalog(data_dir)
    if lap_sets and history_groups:
        final_sets = reconcile_strength_sets_lcs(lap_sets, history_groups, dynamic_catalog=dynamic_catalog)
    elif lap_sets:
        final_sets = []
        for idx, s in enumerate(lap_sets):
            code = int(s.get("action_code") if s.get("action_code") is not None else -1)
            info = resolve_strength_action(code, dynamic_catalog)
            enriched = dict(s)
            enriched["set_index"] = idx + 1
            enriched.setdefault("exercise_key", info["exercise_key"])
            enriched.setdefault("action_name_pt", info["action_name_pt"])
            enriched.setdefault("muscle_group", info["muscle_group"])
            enriched.setdefault("muscle_group_pt", info["muscle_group_pt"])
            final_sets.append(enriched)
    else:
        final_sets = []

    zepp_total_sets = _as_int(raw_dict.get("total_group"))
    if zepp_total_sets is not None and zepp_total_sets <= 0:
        zepp_total_sets = None

    rest_ms = _as_float(raw_dict.get("restTimeBetweenGroupsWithMillis"))
    rest_seconds = int(round(rest_ms / 1000.0)) if rest_ms is not None and rest_ms >= 0 else None

    if final_sets:
        total_sets = len(final_sets)
        total_reps = sum(max(0, int(s.get("reps") or 0)) for s in final_sets)
        weighted = [
            max(0, int(s.get("reps") or 0)) * float(s["weight_kg"])
            for s in final_sets
            if max(0, int(s.get("reps") or 0)) > 0 and s.get("weight_kg") is not None and float(s["weight_kg"]) > 0
        ]
        total_volume_kg = round(sum(weighted), 2) if weighted else None
        exercise_groups = _aggregate_strength_exercise_groups(final_sets, dynamic_catalog=dynamic_catalog)
        return {
            "total_sets": total_sets,
            "zepp_total_sets": zepp_total_sets,
            "total_reps": total_reps,
            "total_volume_kg": total_volume_kg,
            "rest_seconds": rest_seconds,
            "exercise_groups": exercise_groups,
            "sets": final_sets,
        }

    # Sem detail.lap ainda: monta agrupamentos e séries resumidas apenas com strength_training_group.
    if history_groups or zepp_total_sets is not None or rest_seconds is not None:
        fallback_sets = [
            {
                **resolve_strength_action(entry["action_code"], dynamic_catalog),
                "set_index": idx + 1,
                "action_code": entry["action_code"],
                "reps": entry["reps"],
                "weight_value": None,
                "weight_unit": "kg",
                "weight_kg": None,
                "duration_ms": None,
                "avg_hr": None,
                "calories_kcal": None,
            }
            for idx, entry in enumerate(history_groups)
        ]
        total_sets = len(history_groups) if history_groups else (zepp_total_sets or 0)
        total_reps = sum(entry["reps"] for entry in history_groups)
        exercise_groups = _aggregate_strength_exercise_groups(fallback_sets, dynamic_catalog=dynamic_catalog)
        return {
            "total_sets": total_sets,
            "zepp_total_sets": zepp_total_sets,
            "total_reps": total_reps,
            "total_volume_kg": None,
            "rest_seconds": rest_seconds,
            "exercise_groups": exercise_groups,
            "sets": [],
        }
    return None


def _compact_curve(points: list[dict[str, Any]], limit: int = MAX_API_CURVE_POINTS) -> list[dict[str, Any]]:
    """Aggregate large curves while retaining extrema and measurement gaps."""
    if len(points) <= limit:
        return points
    parsed = [(point, _as_float(datetime.fromisoformat(point["timestamp"]).timestamp())) for point in points]
    segments: list[list[tuple[dict[str, Any], float]]] = []
    for point, timestamp in parsed:
        if timestamp is None:
            continue
        if not segments or timestamp - segments[-1][-1][1] > 120:
            segments.append([])
        segments[-1].append((point, timestamp))
    if len(segments) > limit:
        # A separate bucket per isolated segment is required to keep gaps visible.
        # If there are more gaps than buckets, keep the most recent covered points.
        segments = segments[-limit:]
    total = sum(len(segment) for segment in segments) or 1
    remaining = limit
    output: list[dict[str, Any]] = []
    for index, segment in enumerate(segments):
        remaining_segments = len(segments) - index - 1
        quota = remaining if not remaining_segments else max(1, min(remaining - remaining_segments, round(limit * len(segment) / total)))
        bucket_size = max(1, math.ceil(len(segment) / quota))
        for offset in range(0, len(segment), bucket_size):
            bucket = segment[offset:offset + bucket_size]
            values = [float(item[0]["value"]) for item in bucket]
            output.append({"timestamp": bucket[0][0]["timestamp"], "value": sum(values) / len(values),
                           "min": min(values), "max": max(values), "count": len(values)})
        remaining = max(0, limit - len(output))
    return output[-limit:]


def decode_zepp_workout_detail(
    raw: Any,
    summary: dict[str, Any] | None = None,
    sport_code: Any = None,
    *,
    data_dir: Path | str | None = None,
) -> dict[str, Any] | None:
    """Decode verified workout curves, route coordinates, laps and set rows."""
    data = _detail_data(raw)
    start_ts = _track_id(data.get("trackid"))
    if start_ts is None:
        return None
    summary = summary or {}
    duration = _as_float(summary.get("duration_seconds"))
    if duration is None or duration <= 0:
        duration = _as_float(summary.get("run_time"))
    time_deltas = [_as_int(value) for value in _rows(data.get("time"))]
    if duration is None and time_deltas:
        duration = float(min(MAX_ACTIVITY_SECONDS, sum(max(0, value or 0) for value in time_deltas)))
    if duration is not None:
        duration = min(MAX_ACTIVITY_SECONDS, max(0, duration))
    end_ts = start_ts + int(duration or 0)

    allowed_end = end_ts if duration is not None else start_ts + MAX_ACTIVITY_SECONDS
    heart_rate = [point for point in _delta_value_points(data.get("heart_rate"), start_ts, cumulative=True)
                  if 1 <= point["value"] <= 250 and point["timestamp"] <= _timestamp(allowed_end)]
    speed = [point for point in _delta_value_points(data.get("speed"), start_ts)
             if 0 <= point["value"] <= 100 and point["timestamp"] <= _timestamp(allowed_end)]
    cadence, stride = _gait_points(data.get("gait"), start_ts)
    distance = _distance_points(data.get("currentDistance"), start_ts)
    route, dropped_points = _route_points(data, start_ts)
    summary_distance = _as_float(summary.get("dis"))
    laps = _lap_rows(data.get("lap"), start_ts, summary_distance, duration)
    strength = _strength_sets(data, sport_code, data_dir=data_dir)
    raw_series = {
        "heart_rate": ("bpm", heart_rate),
        "speed": ("m/s", speed),
        "cadence": ("steps/min", cadence),
        "stride": ("cm", stride),
        "distance": ("m", distance),
    }
    series = {name: {"unit": unit, "sample_count": len(points), "points": _compact_curve(points)}
              for name, (unit, points) in raw_series.items() if points}
    return {
        "schema_version": 1,
        "decoder": "zepp-workout-detail-v1",
        "start_time": _timestamp(start_ts),
        "end_time": _timestamp(end_ts) if duration is not None else None,
        "duration_seconds": int(duration) if duration is not None else None,
        "series": series,
        "route": route,
        "route_dropped_points": dropped_points,
        "laps": laps,
        "strength_sets": strength,
        "coverage": {name: item["sample_count"] for name, item in series.items()},
    }


def _zepp_summary_number(
    raw_workout: dict[str, Any],
    key: str,
    *,
    allow_zero: bool = False,
    min_value: float = 0.0,
) -> float | None:
    value = raw_workout.get(key)
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or abs(number) == float("inf"):
        return None
    if number < min_value:
        return None
    if not allow_zero and number == 0:
        return None
    return number


def summarize_zepp_workout_list(raw_workout: Any) -> dict[str, float]:
    """Expose lightweight numeric Zepp summary metrics for list/table views without GPS details."""
    if not isinstance(raw_workout, dict):
        return {}
    summary: dict[str, float] = {}
    aerobic_te = _zepp_summary_number(raw_workout, "te", allow_zero=False)
    if aerobic_te is not None:
        summary["aerobic_training_effect"] = round(aerobic_te / 10.0, 1)
    anaerobic_te = _zepp_summary_number(raw_workout, "anaerobic_te", allow_zero=False)
    if anaerobic_te is not None:
        summary["anaerobic_training_effect"] = round(anaerobic_te / 10.0, 1)
    exercise_load = _zepp_summary_number(raw_workout, "exercise_load", allow_zero=False)
    if exercise_load is not None:
        summary["exercise_load"] = round(exercise_load, 1)
    return summary


def summarize_zepp_workout_detail(raw_workout: Any) -> dict[str, float]:
    """Expose only numeric Zepp summary fields with verified units and sentinels filtered."""
    if not isinstance(raw_workout, dict):
        return {}
    summary: dict[str, float] = {}

    gain_cm = _zepp_summary_number(raw_workout, "elevationGain", allow_zero=False)
    if gain_cm is not None:
        summary["elevation_gain_m"] = round(gain_cm / 100.0, 2)
    else:
        for key in ("altitude_ascend", "distance_ascend", "accumulated_gap"):
            val = _zepp_summary_number(raw_workout, key, allow_zero=True)
            if val is not None:
                summary["elevation_gain_m"] = val
                break

    loss_cm = _zepp_summary_number(raw_workout, "elevationLoss", allow_zero=False)
    if loss_cm is not None:
        summary["elevation_loss_m"] = round(loss_cm / 100.0, 2)
    else:
        for key in ("altitude_descend", "distance_descend", "climb_dis_descend"):
            val = _zepp_summary_number(raw_workout, key, allow_zero=True)
            if val is not None:
                summary["elevation_loss_m"] = val
                break

    aerobic_te = _zepp_summary_number(raw_workout, "te", allow_zero=False)
    if aerobic_te is not None:
        summary["aerobic_training_effect"] = round(aerobic_te / 10.0, 1)
    anaerobic_te = _zepp_summary_number(raw_workout, "anaerobic_te", allow_zero=False)
    if anaerobic_te is not None:
        summary["anaerobic_training_effect"] = round(anaerobic_te / 10.0, 1)

    pace_sec_km = None
    for key in ("avgEquivPace", "averageRunningPace"):
        val = _zepp_summary_number(raw_workout, key, allow_zero=False)
        if val is not None:
            pace_sec_km = round(val, 1)
            break
    if pace_sec_km is None:
        raw_pace = _zepp_summary_number(raw_workout, "avg_pace", allow_zero=False)
        if raw_pace is not None:
            pace_sec_km = round(raw_pace * 1000.0, 1) if raw_pace < 20.0 else round(raw_pace, 1)
    if pace_sec_km is not None:
        summary["average_pace_s_per_km"] = pace_sec_km

    direct_mappings: dict[str, tuple[tuple[str, ...], float, int, bool]] = {
        "exercise_load": (("exercise_load",), 1.0, 1, False),
        "average_power_w": (("average_power", "avg_power"), 1.0, 1, False),
        "max_power_w": (("max_power",), 1.0, 1, False),
        "average_cadence_spm": (("avg_frequency", "avg_cadence"), 1.0, 1, False),
        "max_cadence_spm": (("max_frequency", "max_cadence"), 1.0, 1, False),
        "average_stride_length_cm": (("avg_stride_length",), 1.0, 1, False),
        "min_hr_bpm": (("min_heart_rate",), 1.0, 0, False),
        "vo2_max": (("VO2_max",), 1.0, 1, False),
        "moving_time_seconds": (("exerciseTimeWithMillis",), 0.001, 0, False),
        "paused_time_seconds": (("pauseTimeWithMillis",), 0.001, 0, False),
        "avg_ground_contact_ms": (("averageGct",), 1.0, 0, False),
        "avg_vertical_oscillation_mm": (("averageVo",), 1.0, 0, False),
        "avg_vertical_stride_ratio_pct": (("avgVertStrideRatio",), 0.1, 1, False),
    }
    for output_key, (candidates, scale, decimals, allow_zero) in direct_mappings.items():
        for key in candidates:
            val = _zepp_summary_number(raw_workout, key, allow_zero=allow_zero)
            if val is not None:
                scaled = round(val * scale, decimals)
                summary[output_key] = float(int(scaled)) if decimals == 0 else scaled
                break
    return summary
