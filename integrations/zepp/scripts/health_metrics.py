"""Pure normalization of locally saved Zepp JSON snapshots.

This module does not fetch data, write files, or expose source payloads.  It
returns one stable, workbook-ready record for a requested calendar date.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


APP_TIMEZONE_NAME = os.environ.get("APP_TIMEZONE", os.environ.get("ZEPP_TIMEZONE", "America/Sao_Paulo"))
try:
    APP_TIMEZONE = ZoneInfo(APP_TIMEZONE_NAME)
except Exception:
    APP_TIMEZONE = timezone.utc

_DEFAULT_TIMEZONE = APP_TIMEZONE_NAME
_RHR_METHODS = {
    "heart_rate": "zepp_heart_rate_resting",
    "readiness": "zepp_readiness_sleep_rhr",
    "band_data": "zepp_band_sleep_rhr",
}


_RECORD_KEYS = (
    "data_referencia",
    "passos_zepp",
    "calorias_zepp",
    "sono_zepp_min",
    "tempo_na_cama_min",
    "latencia_sono_min",
    "permanencia_pos_acordar_min",
    "eficiencia_sono_pct",
    "cochilos_min",
    "cochilos_qtd",
    "distancia_diaria_m",
    "passos_horarios",
    "sono_profundo_min",
    "sono_leve_min",
    "sono_rem_min",
    "tempo_acordado_min",
    "peso_kg",
    "data_pesagem",
    "imc",
    "fc_repouso_bpm",
    "rhr_method",
    "rhr_stream",
    "fc_media_bpm",
    "hrv_sono_ms",
    "hrv_rmssd_media_ms",
    "hrv_method",
    "hrv_source",
    "amostras_hrv_rmssd",
    "rhr_sono_bpm",
    "spo2_media_pct",
    "spo2_min_pct",
    "spo2_max_pct",
    "amostras_spo2",
    "spo2_odi_index",
    "spo2_osa_decrease_pct",
    "frequencia_respiratoria_rpm",
    "pressao_sistolica_mmhg",
    "pressao_diastolica_mmhg",
    "pai",
    "readiness",
    "carga_diaria",
    "carga_acumulada",
    "faixa_carga_min",
    "faixa_carga_max",
    "treinos_zepp_qtd",
    "duracao_treinos_min",
    "amostras_estresse",
    "amostras_temperatura",
    "temperatura_c",
    "skin_temp_delta_c",
    "desvio_temperatura_c",
    "body_battery_inicial",
    "body_battery_final",
    "all_day_stress_samples",
    "all_day_stress_summary",
    "readiness_components",
    "spo2_max_pct",
    "spo2_measurement_count",
    "spo2_odi_index",
    "spo2_osa_decrease_pct",
    "vo2_max",
    "vo2_max_measured_at",
    "vo2_max_modality",
    "vo2_max_run",
    "vo2_max_walking",
    "status_dados",
)


def _reference_date(value: str | date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


_JSON_CACHE: dict[tuple[str, int], dict[str, Any]] = {}
_DAY_INDEX_CACHE: dict[tuple[int, str, str], tuple[dict[str, Any], dict[date, list[dict[str, Any]]]]] = {}
_HRV_SERIES_CACHE: dict[int, tuple[dict[str, Any], dict[date, list[tuple[datetime, int | float, str | None]]]]] = {}
_BODY_BATTERY_SERIES_CACHE: dict[int, tuple[dict[str, Any], dict[date, list[dict[str, Any]]]]] = {}
_MERGED_EVENT_CACHE: dict[tuple[int, int], tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = {}


def _read_json(data_dir: Path, filename: str) -> tuple[dict[str, Any], bool]:
    """Return a JSON object and whether the source was usable."""
    path = data_dir / filename
    try:
        mtime = path.stat().st_mtime_ns
        cache_key = (str(path), mtime)
        if cache_key in _JSON_CACHE:
            return _JSON_CACHE[cache_key], True
        payload = json.loads(path.read_text(encoding="utf-8"))
        is_dict = isinstance(payload, dict)
        if is_dict:
            for old_key, old_payload in list(_JSON_CACHE.items()):
                if old_key[0] != str(path):
                    continue
                old_id = id(old_payload)
                _JSON_CACHE.pop(old_key, None)
                _HRV_SERIES_CACHE.pop(old_id, None)
                _BODY_BATTERY_SERIES_CACHE.pop(old_id, None)
                for index_key in [key for key in _DAY_INDEX_CACHE if key[0] == old_id]:
                    _DAY_INDEX_CACHE.pop(index_key, None)
                for merged_key, merged_entry in list(_MERGED_EVENT_CACHE.items()):
                    if merged_entry[0] is old_payload or merged_entry[1] is old_payload:
                        merged_id = id(merged_entry[2])
                        _MERGED_EVENT_CACHE.pop(merged_key, None)
                        for index_key in [key for key in _DAY_INDEX_CACHE if key[0] == merged_id]:
                            _DAY_INDEX_CACHE.pop(index_key, None)
            _JSON_CACHE[cache_key] = payload
        return (payload, is_dict)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}, False


def _items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items", [])
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def _records_for_day(
    payload: dict[str, Any], reference: date, collection: str = "items", tz: ZoneInfo | None = None
) -> list[dict[str, Any]]:
    """Return one day of records from a lazily built index.

    Daily history reprocessing asks for many dates from the same large Zepp
    snapshots. Indexing once avoids rescanning and decoding the full history
    for every date while keeping the public one-day parser API unchanged.
    """
    timezone_key = getattr(tz, "key", None) or ("app" if tz is None or tz == APP_TIMEZONE else str(tz))
    key = (id(payload), collection, timezone_key)
    cached = _DAY_INDEX_CACHE.get(key)
    if cached is None or cached[0] is not payload:
        raw = payload.get(collection, [])
        rows = [row for row in raw if isinstance(row, dict)] if isinstance(raw, list) else []
        grouped: dict[date, list[dict[str, Any]]] = {}
        for row in rows:
            day = _day_for_item(row, tz=tz or APP_TIMEZONE)
            if day is not None:
                grouped.setdefault(day, []).append(row)
        cached = (payload, grouped)
        _DAY_INDEX_CACHE[key] = cached
    return cached[1].get(reference, [])


def _items_for_day(payload: dict[str, Any], reference: date) -> list[dict[str, Any]]:
    return _records_for_day(payload, reference, "items")


def _hrv_series_for_day(payload: dict[str, Any], reference: date) -> list[tuple[datetime, int | float, str | None]]:
    cached = _HRV_SERIES_CACHE.get(id(payload))
    if cached is None or cached[0] is not payload:
        grouped: dict[date, list[tuple[datetime, int | float, str | None]]] = {}
        for item in _items(payload):
            value = item.get("value")
            samples = value.get("samples") if isinstance(value, dict) else None
            if not isinstance(samples, list):
                continue
            start = _number(value.get("startTime", item.get("timestamp")))
            if start is None:
                continue
            start_ms = start if start >= 10_000_000_000 else start * 1000
            device = str(value.get("deviceId")) if value.get("deviceId") is not None else None
            for sample in samples:
                if not isinstance(sample, dict):
                    continue
                hrv, offset = _number(sample.get("hrv")), _number(sample.get("s"))
                if hrv is None or hrv <= 0 or offset is None or offset < 0:
                    continue
                try:
                    stamp = datetime.fromtimestamp((start_ms + offset) / 1000, APP_TIMEZONE)
                except (OverflowError, OSError, ValueError):
                    continue
                grouped.setdefault(stamp.date(), []).append((stamp, hrv, device))
        for points in grouped.values():
            points.sort(key=lambda point: point[0])
        cached = (payload, grouped)
        _HRV_SERIES_CACHE[id(payload)] = cached
    return cached[1].get(reference, [])


def _body_battery_series_for_day(
    payload: dict[str, Any], reference: date
) -> list[tuple[datetime, dict[str, int], str | None]]:
    cached = _BODY_BATTERY_SERIES_CACHE.get(id(payload))
    if cached is None or cached[0] is not payload:
        grouped: dict[date, list[dict[str, Any]]] = {}
        for item in _items(payload):
            value = item.get("value")
            samples = value.get("samples") if isinstance(value, dict) else None
            if not isinstance(samples, list):
                continue
            start = _number(value.get("startTime", item.get("timestamp")))
            if start is None:
                continue
            start_ms = start if start > 10_000_000_000 else start * 1000
            item_days: set[date] = set()
            for sample in samples:
                if not isinstance(sample, dict):
                    continue
                offset = _number(sample.get("s")) or 0
                try:
                    sample_day = datetime.fromtimestamp((start_ms + offset) / 1000, APP_TIMEZONE).date()
                except (OverflowError, OSError, ValueError):
                    continue
                item_days.add(sample_day)
            for sample_day in item_days:
                grouped.setdefault(sample_day, []).append(item)
        cached = (payload, grouped)
        _BODY_BATTERY_SERIES_CACHE[id(payload)] = cached
    points: list[tuple[datetime, dict[str, int], str | None]] = []
    for item in cached[1].get(reference, []):
        value = item.get("value")
        samples = value.get("samples") if isinstance(value, dict) else None
        if not isinstance(samples, list):
            continue
        start = _number(value.get("startTime", item.get("timestamp")))
        if start is None:
            continue
        start_ms = start if start > 10_000_000_000 else start * 1000
        device = str(value.get("deviceId")) if value.get("deviceId") is not None else None
        for sample in samples:
            if not isinstance(sample, dict):
                continue
            offset = _number(sample.get("s")) or 0
            try:
                stamp = datetime.fromtimestamp((start_ms + offset) / 1000, APP_TIMEZONE)
            except (OverflowError, OSError, ValueError):
                continue
            if stamp.date() != reference:
                continue
            values = {
                field: int(number)
                for field in ("total", "physical", "mental")
                if (number := _number(sample.get(field))) is not None and 0 <= number <= 100
            }
            if values:
                points.append((stamp, values, device))
    return sorted(points, key=lambda point: point[0])


def _merge_event_payloads(primary: dict[str, Any], supplemental: dict[str, Any]) -> dict[str, Any]:
    """Merge optional event snapshots while removing exact overlap duplicates."""
    key = (id(primary), id(supplemental))
    cached = _MERGED_EVENT_CACHE.get(key)
    if cached is not None and cached[0] is primary and cached[1] is supplemental:
        return cached[2]
    merged: dict[str, dict[str, Any]] = {}
    for item in (*_items(primary), *_items(supplemental)):
        identity = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        merged[identity] = item
    result = dict(primary)
    result["items"] = list(merged.values())
    _MERGED_EVENT_CACHE[key] = (primary, supplemental, result)
    return result


def _day_from_timestamp(
    value: Any,
    tz: ZoneInfo | None = None,
    timezone_name: str | None = None,
) -> date | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        timestamp = float(value.strip()) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(timestamp) or timestamp <= 0:
        return None
    if timestamp > 10_000_000_000:
        timestamp /= 1000.0
    try:
        target_tz = tz or (ZoneInfo(timezone_name) if timezone_name else APP_TIMEZONE)
        return datetime.fromtimestamp(timestamp, target_tz).date()
    except (OverflowError, OSError, ValueError, KeyError):
        return None


def _day_for_item(item: dict[str, Any], tz: ZoneInfo | None = None) -> date | None:
    for key in ("date_time", "date", "dayId"):
        value = item.get(key)
        if isinstance(value, str):
            try:
                return date.fromisoformat(value[:10])
            except ValueError:
                pass

    value = item.get("value")
    if isinstance(value, dict):
        event_day = _day_from_timestamp(value.get("timestamp"), tz=tz)
        if event_day is not None:
            return event_day

    for key in ("timestamp", "trackid", "trackId", "generatedTime", "createTime", "startTime", "start_time"):
        item_day = _day_from_timestamp(item.get(key), tz=tz)
        if item_day is not None:
            return item_day
    return None


def _number(value: Any) -> int | float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value if math.isfinite(float(value)) else None
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = float(value.strip())
    except ValueError:
        return None
    if not math.isfinite(parsed):
        return None
    return int(parsed) if parsed.is_integer() else parsed


def _valid_readiness_number(value: Any) -> int | float | None:
    number = _number(value)
    return None if number == 255 else number


def _decode_band_summary(summary_base64: Any) -> dict[str, Any] | None:
    if not isinstance(summary_base64, str) or not summary_base64:
        return None
    try:
        decoded = base64.b64decode(summary_base64, validate=True).decode("utf-8")
        summary = json.loads(decoded)
    except (ValueError, UnicodeDecodeError, binascii.Error, json.JSONDecodeError):
        return None
    return summary if isinstance(summary, dict) else None


def _has_recorded_sleep_session(sleep: Any) -> bool:
    """Retorna True apenas quando o payload slp do Zepp contém sono efetivamente registrado."""
    if not isinstance(sleep, dict):
        return False
    for key in ("dp", "lt", "dt"):
        val = _number(sleep.get(key))
        if val is not None and val > 0:
            return True
    st = _number(sleep.get("st"))
    ed = _number(sleep.get("ed"))
    if st is not None and ed is not None and st > 0 and ed > 0 and st != ed:
        return True
    stages = sleep.get("stage")
    return isinstance(stages, list) and len(stages) > 0


def _select_band_values(
    payload: dict[str, Any], reference: date, tz: ZoneInfo | None = None
) -> tuple[
    int | float | None,
    int | float | None,
    int | float | None,
    int | float | None,
    int | float | None,
    int | float | None,
    int | float | None,
    str | None,
    str | None,
]:
    entries = _records_for_day(payload, reference, "data", tz=tz or APP_TIMEZONE)
    for entry in entries:
        summary = _decode_band_summary(entry.get("summary"))
        if summary is None:
            continue
        stp = summary.get("stp") or {}
        steps = _number(stp.get("ttl"))
        calories = _number(stp.get("cal"))
        sleep = summary.get("slp") or {}
        deep_sleep = None
        light_sleep = None
        rem_sleep = None
        awake_sleep = None
        sleep_start = None
        sleep_end = None
        sleep_minutes = None
        if _has_recorded_sleep_session(sleep):
            deep_sleep = _number(sleep.get("dp"))
            light_sleep = _number(sleep.get("lt"))
            rem_sleep = _number(sleep.get("dt"))
            awake_sleep = _number(sleep.get("wk"))
            st = _number(sleep.get("st"))
            ed = _number(sleep.get("ed"))
            if st is not None and ed is not None and st > 0 and ed > 0 and st != ed:
                tz_to_use = tz or APP_TIMEZONE
                try:
                    sleep_start = datetime.fromtimestamp(st, tz=tz_to_use).isoformat()
                    sleep_end = datetime.fromtimestamp(ed, tz=tz_to_use).isoformat()
                except Exception:
                    pass
            if any(value is not None for value in (deep_sleep, light_sleep, rem_sleep)):
                sleep_minutes = (deep_sleep or 0) + (light_sleep or 0) + (rem_sleep or 0)
        return steps, calories, sleep_minutes, deep_sleep, light_sleep, rem_sleep, awake_sleep, sleep_start, sleep_end
    return None, None, None, None, None, None, None, None, None


def _decode_band_hourly_steps(raw_b64: Any, expected_total: int | float | None = None) -> dict[str, Any] | None:
    """Decodifica a matriz binária `band_data.data` (byte offset 2) em 24 buckets horários."""
    if not isinstance(raw_b64, str) or not raw_b64.strip():
        return None
    try:
        raw = base64.b64decode(raw_b64, validate=True)
    except (ValueError, binascii.Error):
        return None
    if len(raw) == 11520:
        stride = 8
    elif len(raw) == 4320:
        stride = 3
    else:
        return None
    per_minute = [raw[i + 2] for i in range(0, len(raw), stride)]
    total_steps = sum(per_minute)
    if expected_total is not None and expected_total > 0:
        # Aceita divergência mínima de arredondamento, descarta desalinhamento de contrato.
        tolerance = max(5.0, float(expected_total) * 0.02)
        if abs(total_steps - float(expected_total)) > tolerance:
            return None
    hourly = [sum(per_minute[h * 60 : (h + 1) * 60]) for h in range(24)]
    active_minutes = sum(1 for value in per_minute if value > 0)
    sedentary_minutes = 1440 - active_minutes
    return {
        "hourly": hourly,
        "total_steps": total_steps,
        "active_minutes": active_minutes,
        "sedentary_minutes": sedentary_minutes,
    }


def _select_advanced_band_metrics(
    payload: dict[str, Any],
    reference: date,
    sleep_minutes: int | float | None,
    tz: ZoneInfo | None = None,
) -> dict[str, Any]:
    """Extrai métricas avançadas de sono (`obt/ebt/is/lb/odd_stage/rhr`), distância e passos horários."""
    out: dict[str, Any] = {
        "tempo_na_cama_min": None,
        "latencia_sono_min": None,
        "permanencia_pos_acordar_min": None,
        "eficiencia_sono_pct": None,
        "cochilos_min": None,
        "cochilos_qtd": None,
        "slp_rhr_bpm": None,
        "distancia_diaria_m": None,
        "passos_horarios": None,
    }
    entries = _records_for_day(payload, reference, "data", tz=tz or APP_TIMEZONE)
    for entry in entries:
        summary = _decode_band_summary(entry.get("summary"))
        if summary is None:
            continue
        stp = summary.get("stp") if isinstance(summary.get("stp"), dict) else {}
        steps_total = _number(stp.get("ttl"))
        daily_dist = _number(stp.get("dis"))
        if daily_dist is not None and daily_dist >= 0:
            out["distancia_diaria_m"] = float(daily_dist)
        out["passos_horarios"] = _decode_band_hourly_steps(entry.get("data"), steps_total)

        sleep = summary.get("slp") if isinstance(summary.get("slp"), dict) else {}
        if _has_recorded_sleep_session(sleep):
            obt = _number(sleep.get("obt"))
            ebt = _number(sleep.get("ebt"))
            if (
                obt is not None
                and ebt is not None
                and isinstance(obt, (int, float))
                and isinstance(ebt, (int, float))
                and ebt > obt
            ):
                in_bed = int(round(ebt - obt))
                if 0 < in_bed <= 24 * 60:
                    out["tempo_na_cama_min"] = in_bed
                    if sleep_minutes is not None and float(sleep_minutes) > 0 and in_bed >= float(sleep_minutes):
                        out["eficiencia_sono_pct"] = round(float(sleep_minutes) / float(in_bed) * 100.0, 1)

            onset = _number(sleep.get("is"))
            if onset is not None and 0 <= float(onset) <= 360:
                out["latencia_sono_min"] = int(round(float(onset)))

            linger = _number(sleep.get("lb"))
            if linger is not None and 0 <= float(linger) <= 360:
                out["permanencia_pos_acordar_min"] = int(round(float(linger)))

            slp_rhr = _number(sleep.get("rhr"))
            if slp_rhr is not None and 20 <= float(slp_rhr) <= 250:
                out["slp_rhr_bpm"] = int(round(float(slp_rhr)))

        odd_stages = sleep.get("odd_stage")
        if isinstance(odd_stages, list) and odd_stages:
            nap_segments: list[tuple[int, int, int]] = []
            for seg in odd_stages:
                if not isinstance(seg, dict):
                    continue
                mode = _number(seg.get("mode"))
                start_m = _number(seg.get("start"))
                stop_m = _number(seg.get("stop"))
                if mode is None or start_m is None or stop_m is None or stop_m < start_m or (stop_m - start_m) > 24 * 60:
                    continue
                nap_segments.append((int(start_m), int(stop_m), int(mode)))
            if nap_segments:
                nap_segments.sort(key=lambda s: s[0])
                asleep_mins = sum((stop_m - start_m + 1) for start_m, stop_m, mode in nap_segments if mode != 7)
                episodes = 0
                last_stop: int | None = None
                for start_m, stop_m, mode in nap_segments:
                    if mode == 7:
                        continue
                    if last_stop is None or (start_m - last_stop) > 15:
                        episodes += 1
                    last_stop = max(last_stop, stop_m) if last_stop is not None else stop_m
                if asleep_mins > 0 and episodes > 0:
                    out["cochilos_min"] = asleep_mins
                    out["cochilos_qtd"] = episodes
        return out
    return out


def _band_heart_rate_samples(payload: dict[str, Any], reference: date) -> list[tuple[datetime, int, str | None]]:
    """Decode Zepp's 1,440 byte, one-minute heart-rate series for a local day."""
    out: list[tuple[datetime, int, str | None]] = []
    entries = _records_for_day(payload, reference, "data")
    midnight = datetime.combine(reference, datetime.min.time(), tzinfo=APP_TIMEZONE)
    for entry in entries:
        raw = entry.get("data_hr")
        if not isinstance(raw, str):
            continue
        try:
            decoded = base64.b64decode(raw, validate=True)
        except (ValueError, binascii.Error):
            continue
        if len(decoded) == 1440:
            device = str(entry.get("device_id")) if entry.get("device_id") is not None else None
            out.extend((midnight + timedelta(minutes=minute), bpm, device) for minute, bpm in enumerate(decoded) if 25 <= bpm <= 250)
    return out


def _select_training_load(payload: dict[str, Any], reference: date) -> dict[str, int | float | None]:
    for item in _items_for_day(payload, reference):
        return {
            "carga_diaria": _number(item.get("currnetDayTrainLoad")),
            "carga_acumulada": _number(item.get("wtlSum")),
            "faixa_carga_min": _number(item.get("wtlSumOptimalMin")),
            "faixa_carga_max": _number(item.get("wtlSumOptimalMax")),
        }
    return {key: None for key in ("carga_diaria", "carga_acumulada", "faixa_carga_min", "faixa_carga_max")}


def _select_weight(payload: dict[str, Any], reference: date) -> tuple[int | float | None, str | None, int | float | None]:
    candidates: list[tuple[date, dict[str, Any], dict[str, Any]]] = []
    for item in _items_for_day(payload, reference):
        member_id = item.get("memberId")
        if member_id is not None and str(member_id).strip() not in ("", "-1"):
            # Ignora pesagens de outros membros em balança compartilhada da família.
            continue
        item_day = _day_from_timestamp(item.get("generatedTime")) or _day_from_timestamp(item.get("createTime"))
        summary = item.get("summary")
        if item_day is None or item_day != reference or not isinstance(summary, dict):
            continue
        weight = _number(summary.get("weight"))
        if weight is not None and 20 <= float(weight) <= 350:
            candidates.append((item_day, summary, item))
    if not candidates:
        return None, None, None
    measured_on, summary, item = max(candidates, key=lambda candidate: candidate[0])
    weight_val = _number(summary.get("weight"))
    bmi_val = _number(summary.get("bmi"))
    height_cm = _number(summary.get("height")) or _number(item.get("height"))
    if weight_val is not None and height_cm is not None and 80 <= float(height_cm) <= 250:
        expected_bmi = round(float(weight_val) / ((float(height_cm) / 100.0) ** 2), 1)
        if bmi_val is None or float(bmi_val) <= 0 or abs(float(bmi_val) - expected_bmi) > 2.5:
            bmi_val = expected_bmi
    return weight_val, measured_on.isoformat(), bmi_val


def _heart_rate_values(payload: dict[str, Any], reference: date) -> tuple[int | float | None, int | float | None]:
    day_items = _items_for_day(payload, reference)
    values: list[int | float | None] = []
    for item in day_items:
        encoded = item.get("heartRateData")
        if isinstance(encoded, str):
            try:
                raw = base64.b64decode(encoded, validate=True)
                if len(raw) == 1 and 25 <= raw[0] <= 250:
                    values.append(raw[0])
                    continue
            except (ValueError, binascii.Error):
                pass
        values.append(_number(item.get("value")))
    valid_values = [value for value in values if value is not None]
    average = sum(valid_values) / len(valid_values) if valid_values else None
    resting_values = [
        _number(item.get("value"))
        for item in day_items
        if item.get("type") == 1 or item.get("subType") == "resting"
    ]
    resting = next((value for value in reversed(resting_values) if value is not None), None)
    return resting, average


def _readiness_values(payload: dict[str, Any], reference: date) -> tuple[int | float | None, int | float | None, int | float | None]:
    candidates = _items_for_day(payload, reference)
    if not candidates:
        return None, None, None

    def update_time(item: dict[str, Any]) -> float:
        value = item.get("value")
        if not isinstance(value, dict):
            return float("-inf")
        timestamp = value.get("timestampUpdate", item.get("timestamp", 0))
        return float(timestamp) if isinstance(timestamp, (int, float)) else float("-inf")

    latest = max(candidates, key=update_time)
    value = latest.get("value")
    if not isinstance(value, dict):
        return None, None, None
    return (
        _valid_readiness_number(value.get("rdnsScore")),
        _valid_readiness_number(value.get("sleepHRV")),
        _valid_readiness_number(value.get("sleepRHR")),
    )


def read_resting_heart_rate_methods(
    data_dir: Path, days: list[date],
) -> dict[date, tuple[int | float, str]]:
    """Corroborate legacy daily values against the retained dedicated streams."""
    heart_rate, heart_rate_available = _read_json(data_dir, "heart_rate.json")
    readiness, readiness_available = _read_json(data_dir, "readiness.json")
    if not heart_rate_available or not readiness_available:
        return {}
    results = {}
    for day in days:
        resting_hr, _ = _heart_rate_values(heart_rate, day)
        if resting_hr is not None:
            results[day] = (resting_hr, _RHR_METHODS["heart_rate"])
            continue
        _, _, sleep_rhr = _readiness_values(readiness, day)
        if sleep_rhr is not None:
            results[day] = (sleep_rhr, _RHR_METHODS["readiness"])
    return results


def _readiness_components(payload: dict[str, Any], reference: date) -> dict[str, int | float]:
    candidates = _items_for_day(payload, reference)
    if not candidates:
        return {}
    latest = max(candidates, key=lambda item: _number((item.get("value") or {}).get("timestampUpdate")) or 0
                 if isinstance(item.get("value"), dict) else 0)
    value = latest.get("value")
    if not isinstance(value, dict):
        return {}
    result: dict[str, int | float] = {}
    for key, raw in value.items():
        normalized_key = str(key).lower()
        if "time" in normalized_key or normalized_key.endswith("id"):
            continue
        number = _valid_readiness_number(raw)
        if number is not None and number not in (32767, -32768):
            result[str(key)] = number
    return result


def get_workout_duration_seconds(workout: dict[str, Any]) -> int | float | None:
    """Extrai a duração do treino em segundos de forma normalizada."""
    for key in ("duration_min", "duration_minutes"):
        val = _number(workout.get(key))
        if val is not None and val > 0:
            return val * 60.0
    for key in ("run_time", "runtime", "duration", "durationTime", "totalTime", "total_time"):
        val = _number(workout.get(key))
        if val is not None and val > 0:
            return val
    return None


def _workout_values(
    payload: dict[str, Any],
    reference: date | None = None,
    tz: ZoneInfo | None = None,
) -> tuple[int | None, int | float | None]:
    if not isinstance(payload, dict) or payload.get("error") or not payload:
        return None, None

    data = payload.get("data")
    summaries = data.get("summary") if isinstance(data, dict) else None
    if not isinstance(summaries, list):
        return None, None

    if not summaries:
        return 0, None

    effective_tz = tz or APP_TIMEZONE
    workouts = (
        _records_for_day(data, reference, "summary", tz=effective_tz)
        if reference is not None else [workout for workout in summaries if isinstance(workout, dict)]
    )
    if not workouts:
        return 0, None

    durations: list[float] = []
    for workout in workouts:
        dur_sec = get_workout_duration_seconds(workout)
        if dur_sec is not None:
            dur_min = round(dur_sec / 60.0, 1) if dur_sec >= 60 else round(dur_sec, 1)
            durations.append(dur_min)
    return len(workouts), (round(sum(durations), 1) if durations else None)


def _count_items_for_day(payload: dict[str, Any], reference: date) -> int:
    """Count top-level event items only; opaque nested payloads stay opaque."""
    return len(_items_for_day(payload, reference))


def _walk_metric_numbers(node: Any, aliases: set[str]) -> list[int | float]:
    if isinstance(node, str) and node[:1] in {"{", "["}:
        try:
            return _walk_metric_numbers(json.loads(node), aliases)
        except json.JSONDecodeError:
            return []
    values: list[int | float] = []
    if isinstance(node, dict):
        for key, value in node.items():
            normalized = str(key).replace("_", "").lower()
            if normalized in aliases:
                number = _number(value)
                if number is not None:
                    values.append(number)
            values.extend(_walk_metric_numbers(value, aliases))
    elif isinstance(node, list):
        for value in node:
            values.extend(_walk_metric_numbers(value, aliases))
    return values


def _event_metric_values(payload: dict[str, Any], reference: date, aliases: set[str], *, include_zero: bool = False) -> list[int | float]:
    values: list[int | float] = []
    for item in _items_for_day(payload, reference):
        values.extend(_walk_metric_numbers(item, aliases))
    return [value for value in values if value >= 0] if include_zero else [value for value in values if value > 0]


def _aggregate(values: list[int | float]) -> tuple[int | float | None, int | float | None, int | float | None, int]:
    if not values:
        return None, None, None, 0
    average = sum(values) / len(values)
    return average, min(values), max(values), len(values)


def _hrv_rmssd_values(payload: dict[str, Any], reference: date) -> list[int | float]:
    # HRVRMSSD samples encode `s` as an offset already in milliseconds.
    return [value for _, value, _ in _hrv_series_for_day(payload, reference)]


def _hrv_rmssd_series(payload: dict[str, Any], reference: date) -> list[tuple[datetime, int | float, str | None]]:
    return _hrv_series_for_day(payload, reference)


def _respiratory_rate_series(payload: dict[str, Any], reference: date) -> list[tuple[datetime, int, str | None]]:
    """Decode the documented 1440-byte local-day respiration grid, keeping zero gaps absent."""
    points: list[tuple[datetime, int, str | None]] = []
    for item in _items_for_day(payload, reference):
        val = item.get("value")
        if isinstance(val, dict):
            measurements_b64 = val.get("measurements")
            if isinstance(measurements_b64, str):
                try:
                    raw_bytes = base64.b64decode(measurements_b64, validate=True)
                except (ValueError, binascii.Error):
                    raw_bytes = b""
                if len(raw_bytes) == 1440:
                    for minute, bpm in enumerate(raw_bytes):
                        if not 4 <= bpm <= 60:
                            continue
                        stamp = datetime.combine(reference, datetime.min.time(), tzinfo=APP_TIMEZONE) + timedelta(minutes=minute)
                        device = val.get("deviceId", item.get("deviceId"))
                        points.append((stamp, bpm, str(device) if device is not None else None))
        for number in _walk_metric_numbers(item, {"respiratoryrate", "breathsperminute", "respirationrate", "rate"}):
            if 4 <= number <= 60:
                stamp_number = _number(item.get("timestamp"))
                if stamp_number is not None:
                    if stamp_number < 10_000_000_000:
                        stamp_number *= 1000
                    try:
                        stamp = datetime.fromtimestamp(stamp_number / 1000, APP_TIMEZONE)
                    except (OverflowError, OSError, ValueError):
                        continue
                    if stamp.date() == reference:
                        points.append((stamp, int(number), str(item.get("deviceId")) if item.get("deviceId") is not None else None))
    return sorted(set(points))


def _respiratory_rate_values(payload: dict[str, Any], reference: date) -> list[int]:
    return [value for _, value, _ in _respiratory_rate_series(payload, reference)]


def _pai_values(payload: dict[str, Any], reference: date) -> tuple[float | None, float | None, dict[str, int | float | None]]:
    for item in _items_for_day(payload, reference):
        total_pai = _number(item.get("totalPai", item.get("total_pai", item.get("totalPaiScore"))))
        daily_pai = _number(item.get("dailyPai", item.get("daily_pai", item.get("pai"))))
        zones = {key: _number(item.get(field)) for key, field in (("low", "lowZonePai"), ("medium", "mediumZonePai"), ("high", "highZonePai"),
            ("low_minutes", "lowZoneMinutes"), ("medium_minutes", "mediumZoneMinutes"), ("high_minutes", "highZoneMinutes"))}
        return total_pai, daily_pai, zones
    total_values = _event_metric_values(payload, reference, {"totalpai", "totalpaiscore"}, include_zero=True)
    daily_values = _event_metric_values(payload, reference, {"dailypai", "pai", "paiindex"}, include_zero=True)
    return (total_values[-1] if total_values else None), (daily_values[-1] if daily_values else None), {}


def _pai_score_value(payload: dict[str, Any], reference: date) -> float | None:
    total, daily, _ = _pai_values(payload, reference)
    return total if total is not None else daily


def _vo2_measurement_details(payload: dict[str, Any], reference: date) -> dict[str, Any]:
    """Separa leituras de VO2 Max por modalidade (`run` vs `walking`) sem misturar estimativas."""
    run_candidates: list[tuple[date, int | float]] = []
    walk_candidates: list[tuple[date, int | float]] = []
    generic_candidates: list[tuple[date, int | float]] = []

    for item in _items(payload):
        item_day = _day_for_item(item)
        if item_day is None or item_day > reference:
            continue
        value = item.get("value")
        sources = [item, value] if isinstance(value, dict) else [item]

        run_val = None
        walk_val = None
        gen_val = None
        for source in sources:
            if run_val is None:
                for key in ("vo2_max_run", "vo2MaxRun"):
                    candidate = _number(source.get(key))
                    if candidate not in (None, 0) and 10 <= float(candidate) <= 100:
                        run_val = candidate
                        break
            if walk_val is None:
                for key in ("vo2_max_walking", "vo2MaxWalking"):
                    candidate = _number(source.get(key))
                    if candidate not in (None, 0) and 10 <= float(candidate) <= 100:
                        walk_val = candidate
                        break
            if gen_val is None:
                for key in ("vo2Max", "vo2_max", "value"):
                    candidate = _number(source.get(key))
                    if candidate not in (None, 0) and 10 <= float(candidate) <= 100:
                        gen_val = candidate
                        break
        if gen_val is None and not isinstance(value, dict):
            candidate = _number(value)
            if candidate not in (None, 0) and 10 <= float(candidate) <= 100:
                gen_val = candidate

        if run_val is not None:
            run_candidates.append((item_day, run_val))
        if walk_val is not None:
            walk_candidates.append((item_day, walk_val))
        if gen_val is not None and run_val is None and walk_val is None:
            generic_candidates.append((item_day, gen_val))

    latest_run = max(run_candidates, key=lambda c: c[0]) if run_candidates else None
    latest_walk = max(walk_candidates, key=lambda c: c[0]) if walk_candidates else None
    latest_gen = max(generic_candidates, key=lambda c: c[0]) if generic_candidates else None

    chosen: tuple[date, int | float, str | None] | None = None
    pool: list[tuple[date, int | float, int, str | None]] = []
    if latest_run is not None:
        pool.append((latest_run[0], latest_run[1], 2, "run"))
    if latest_walk is not None:
        pool.append((latest_walk[0], latest_walk[1], 1, "walking"))
    if latest_gen is not None:
        pool.append((latest_gen[0], latest_gen[1], 0, None))
    if pool:
        day, val, _prio, modality = max(pool, key=lambda entry: (entry[0], entry[2]))
        chosen = (day, val, modality)

    return {
        "vo2_max": chosen[1] if chosen else None,
        "vo2_max_measured_at": chosen[0].isoformat() if chosen else None,
        "vo2_max_modality": chosen[2] if chosen else None,
        "vo2_max_run": latest_run[1] if latest_run else None,
        "vo2_max_walking": latest_walk[1] if latest_walk else None,
    }


def _vo2_measurement(payload: dict[str, Any], reference: date) -> tuple[int | float | None, str | None]:
    details = _vo2_measurement_details(payload, reference)
    return details["vo2_max"], details["vo2_max_measured_at"]


def _vo2_value(payload: dict[str, Any], reference: date) -> int | float | None:
    return _vo2_measurement(payload, reference)[0]


def _vo2_measured_date(payload: dict[str, Any], reference: date) -> str | None:
    return _vo2_measurement(payload, reference)[1]


def reconcile_metric(
    zepp_value: Any,
    google_value: Any,
    primary_source: str = "Zepp",
) -> tuple[Any | None, str]:
    """Prefer Zepp, use Google Health only when Zepp has no value."""
    if zepp_value is not None:
        return zepp_value, primary_source
    if google_value is not None:
        return google_value, "Google Health"
    return None, "indisponível"


def merge_google_health_metrics(zepp_record: dict[str, Any], google_metrics: Any) -> dict[str, Any]:
    """Add optional Google Health values while retaining every Zepp record field.

    ``google_metrics`` is intentionally duck-typed so this pure reconciler
    stays independent from the runtime HTTP/token reader.
    """
    record = dict(zepp_record)
    google_steps = getattr(google_metrics, "steps", None)
    google_sleep = getattr(google_metrics, "sleep_minutes", None)
    consolidated_steps, steps_source = reconcile_metric(record.get("passos_zepp"), google_steps)
    consolidated_sleep, sleep_source = reconcile_metric(record.get("sono_zepp_min"), google_sleep)

    record["passos_google_health"] = google_steps
    record["passos_consolidado"] = consolidated_steps
    record["fonte_passos"] = steps_source
    record["sono_google_health_min"] = google_sleep
    record["sono_consolidado_min"] = consolidated_sleep
    record["fonte_sono"] = sleep_source

    errors = getattr(google_metrics, "errors", ())
    safe_errors = [error for error in errors if isinstance(error, str) and error]
    if safe_errors:
        status = record.get("status_dados")
        prefix = status.strip().rstrip(".") if isinstance(status, str) and status.strip() else "dados normalizados do Zepp"
        record["status_dados"] = f"{prefix}. Google Health: {'; '.join(safe_errors)}."
    return record



def _temperature_values(payload: dict[str, Any], reference: date) -> tuple[float | None, int | None]:
    for item in _items_for_day(payload, reference):
        val = item.get("value")
        if isinstance(val, dict):
            calibrated = _number(val.get("skinTempCalibrated"))
            score = _number(val.get("skinTempScore"))
            # 255 and 32767 are invalid sentinel values in Zepp API
            if calibrated is not None and calibrated not in (255, 32767, -32768) and abs(calibrated) < 1000:
                delta_c = round(calibrated / 100.0, 2)
                score_val = int(score) if score is not None and score <= 100 else None
                return delta_c, score_val
    return None, None


def _sleep_score_values(payload: dict[str, Any], reference: date) -> tuple[int | float | None, int | float | None]:
    for entry in _records_for_day(payload, reference, "data"):
        summary = _decode_band_summary(entry.get("summary")) or {}
        sleep = summary.get("slp") if isinstance(summary, dict) else None
        if not isinstance(sleep, dict) or not _has_recorded_sleep_session(sleep):
            continue
        return _number(sleep.get("ss")), _number(sleep.get("wc"))
    return None, None


def _body_battery_values(payload: dict[str, Any], reference: date) -> tuple[int | None, int | None]:
    """Extrai valor inicial e final do Body Battery para o dia de referência."""
    day_items = _items_for_day(payload, reference)
    if not day_items:
        return None, None

    valid_samples: list[tuple[float, int]] = []
    for it in day_items:
        val = it.get("value")
        if isinstance(val, dict) and isinstance(val.get("samples"), list):
            start = _number(val.get("startTime", it.get("timestamp")))
            if start is None:
                continue
            start_ms = start if start > 10_000_000_000 else start * 1000
            for sample in val["samples"]:
                if not isinstance(sample, dict):
                    continue
                offset = _number(sample.get("s")) or 0
                ts = start_ms + offset
                if _day_from_timestamp(ts) != reference:
                    continue
                score = _number(sample.get("total"))
                if score is not None and 0 <= score <= 100:
                    valid_samples.append((ts, int(score)))
            continue
        score = None
        ts = None
        if isinstance(val, dict):
            score = next((_number(val.get(field)) for field in ("value", "score", "bodyBattery") if val.get(field) is not None), None)
            ts = _number(val.get("timestamp") or it.get("timestamp"))
        else:
            score = _number(val if val is not None else it.get("value"))
            ts = _number(it.get("timestamp"))

        if score is not None and 0 <= score <= 100 and ts is not None and ts > 0:
            valid_samples.append((float(ts or 0), int(score)))

    if not valid_samples:
        return None, None

    valid_samples.sort(key=lambda x: x[0])
    return valid_samples[0][1], valid_samples[-1][1]


def _body_battery_series(payload: dict[str, Any], reference: date) -> list[tuple[datetime, dict[str, int], str | None]]:
    return _body_battery_series_for_day(payload, reference)


def _all_day_stress_values(payload: dict[str, Any], reference: date) -> tuple[dict[str, int | float | None], list[tuple[datetime, int | float, str | None]]]:
    summary: dict[str, int | float | None] = {}
    series: list[tuple[datetime, int | float, str | None]] = []
    for item in _items_for_day(payload, reference):
        for field in ("avgStress", "minStress", "maxStress", "relaxProportion", "normalProportion", "mediumProportion", "highProportion"):
            summary[field] = _number(item.get(field))
        raw = item.get("data")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                raw = None
        if not isinstance(raw, list):
            continue
        for point in raw:
            if not isinstance(point, dict):
                continue
            ts, score = _number(point.get("time")), _number(point.get("value"))
            if ts is None or score is None:
                continue
            stamp = datetime.fromtimestamp(ts / (1000 if ts > 10_000_000_000 else 1), APP_TIMEZONE)
            if stamp.date() == reference:
                device = str(item.get("deviceId")) if item.get("deviceId") is not None else None
                series.append((stamp, score, device))
    return summary, sorted(series)


def build_zepp_daily_record(data_dir: str | Path, reference_date: str | date | datetime) -> dict[str, Any]:
    """Build a stable normalized Zepp record for ``reference_date``.

    ``data_dir`` is read-only input. Missing or invalid snapshot files produce
    null metrics and a concise status message rather than an exception.
    """
    reference = _reference_date(reference_date)
    directory = Path(data_dir)
    payloads: dict[str, dict[str, Any]] = {}
    available: dict[str, bool] = {}
    for name in (
        "band_data",
        "training_load",
        "weight",
        "heart_rate",
        "readiness",
        "workout_history",
        "stress",
        "temperature",
        "vo2_max",
        "hrv",
        "spo2",
        "spo2_odi",
        "spo2_osa",
        "respiratory",
        "blood_pressure",
        "pai",
        "body_battery",
        "all_day_stress",
    ):
        payloads[name], available[name] = _read_json(directory, f"{name}.json")

    spo2_all, _ = _read_json(directory, "spo2_all.json")
    if _items(spo2_all):
        payloads["spo2"] = _merge_event_payloads(payloads["spo2"], spo2_all)

    steps, calories, sleep_minutes, deep_sleep, light_sleep, rem_sleep, awake_sleep, sleep_start, sleep_end = _select_band_values(payloads["band_data"], reference, tz=APP_TIMEZONE)
    adv_band = _select_advanced_band_metrics(payloads["band_data"], reference, sleep_minutes, tz=APP_TIMEZONE)
    sleep_score, sleep_awakenings = _sleep_score_values(payloads["band_data"], reference)
    load = _select_training_load(payloads["training_load"], reference)
    weight, weighing_date, bmi = _select_weight(payloads["weight"], reference)
    resting_hr, average_hr = _heart_rate_values(payloads["heart_rate"], reference)
    readiness, sleep_hrv, sleep_rhr = _readiness_values(payloads["readiness"], reference)
    rhr_stream = "readiness" if sleep_rhr is not None else None
    if sleep_rhr is None and adv_band.get("slp_rhr_bpm") is not None:
        sleep_rhr = adv_band["slp_rhr_bpm"]
        rhr_stream = "band_data"
    if resting_hr is not None:
        rhr_stream = "heart_rate"
    rhr_method = _RHR_METHODS[rhr_stream] if rhr_stream is not None else None
    vo2_details = _vo2_measurement_details(payloads["vo2_max"], reference)
    workout_count, workout_duration = _workout_values(payloads["workout_history"], reference)
    delta_temp_c, temp_score = _temperature_values(payloads["temperature"], reference)
    bb_init, bb_final = _body_battery_values(payloads["body_battery"], reference)
    hrv_rmssd = _hrv_rmssd_values(payloads["hrv"], reference)
    hrv_rmssd_avg = (sum(hrv_rmssd) / len(hrv_rmssd)) if hrv_rmssd else None
    spo2_avg, spo2_min, spo2_max, spo2_count = _aggregate(
        _event_metric_values(payloads["spo2"], reference, {"spo2", "bloodoxygen", "oxygensaturation", "oxygensaturationpercent"})
    )
    respiratory_series = _respiratory_rate_series(payloads["respiratory"], reference)
    respiratory_values = [value for _, value, _ in respiratory_series]
    respiratory_avg = (sum(respiratory_values) / len(respiratory_values)) if respiratory_values else None
    systolic_values = _event_metric_values(payloads["blood_pressure"], reference, {"systolic", "systolicbp", "sbp"})
    diastolic_values = _event_metric_values(payloads["blood_pressure"], reference, {"diastolic", "diastolicbp", "dbp"})
    odi_values = _event_metric_values(payloads["spo2_odi"], reference, {"odi", "odindex"}, include_zero=True)
    osa_decrease_values = _event_metric_values(payloads["spo2_osa"], reference, {"spodecrease", "spo2decrease"}, include_zero=True)
    pai_total, pai_daily, pai_zones = _pai_values(payloads["pai"], reference)
    pai = pai_total if pai_total is not None else pai_daily
    all_day_stress, stress_series = _all_day_stress_values(payloads["all_day_stress"], reference)
    readiness_components = _readiness_components(payloads["readiness"], reference)
    battery_series = _body_battery_series(payloads["body_battery"], reference)
    hrv_series = _hrv_rmssd_series(payloads["hrv"], reference)
    band_hr_series = _band_heart_rate_samples(payloads["band_data"], reference)
    heart_rate_payload_series: list[tuple[datetime, int | float, str | None]] = []
    for item in _items_for_day(payloads["heart_rate"], reference):
        bpm = None
        encoded = item.get("heartRateData")
        if isinstance(encoded, str):
            try:
                raw_hr = base64.b64decode(encoded, validate=True)
                if len(raw_hr) == 1 and 25 <= raw_hr[0] <= 250:
                    bpm = raw_hr[0]
            except (ValueError, binascii.Error):
                pass
        if bpm is None:
            candidate = _number(item.get("value"))
            if candidate is not None and 25 <= candidate <= 250:
                bpm = candidate
        ts = _number(item.get("generatedTime", item.get("timestamp")))
        if bpm is not None and ts is not None and ts > 0:
            if ts < 10_000_000_000:
                ts *= 1000
            try:
                stamp = datetime.fromtimestamp(ts / 1000, APP_TIMEZONE)
            except (OverflowError, OSError, ValueError):
                continue
            if stamp.date() == reference:
                raw_device = item.get("deviceId", item.get("device_id"))
                device = str(raw_device) if raw_device is not None else None
                heart_rate_payload_series.append((stamp, bpm, device))

    if calories is None:
        w_cals = [
            _number(w.get("calorie"))
            for w in _records_for_day(payloads.get("workout_history", {}).get("data", {}), reference, "summary")
            if _number(w.get("calorie")) is not None
        ]
        if w_cals:
            calories = int(round(sum(w_cals)))

    missing = []
    if resting_hr is None and average_hr is None:
        missing.append("ausência de frequência cardíaca")
    if steps is None and sleep_minutes is None:
        missing.append("ausência de passos/sono")
    unavailable = [name for name, is_available in available.items() if not is_available]
    status_parts = ["dados normalizados do Zepp"]
    if missing:
        status_parts.append("; ".join(missing))
    if unavailable:
        status_parts.append("arquivos indisponíveis: " + ", ".join(unavailable))

    return {
        "data_referencia": reference.isoformat(),
        "passos_zepp": steps,
        "calorias_zepp": calories,
        "sono_zepp_min": sleep_minutes,
        "tempo_na_cama_min": adv_band.get("tempo_na_cama_min"),
        "latencia_sono_min": adv_band.get("latencia_sono_min"),
        "permanencia_pos_acordar_min": adv_band.get("permanencia_pos_acordar_min"),
        "eficiencia_sono_pct": adv_band.get("eficiencia_sono_pct"),
        "cochilos_min": adv_band.get("cochilos_min"),
        "cochilos_qtd": adv_band.get("cochilos_qtd"),
        "distancia_diaria_m": adv_band.get("distancia_diaria_m"),
        "passos_horarios": adv_band.get("passos_horarios"),
        "sono_profundo_min": deep_sleep,
        "sono_leve_min": light_sleep,
        "sono_rem_min": rem_sleep,
        "tempo_acordado_min": awake_sleep,
        "sono_inicio": sleep_start,
        "sono_fim": sleep_end,
        "peso_kg": weight,
        "data_pesagem": weighing_date,
        "imc": bmi,
        "fc_repouso_bpm": resting_hr,
        "rhr_method": rhr_method,
        "rhr_stream": rhr_stream,
        "fc_media_bpm": average_hr,
        "hrv_sono_ms": sleep_hrv,
        "hrv_rmssd_media_ms": hrv_rmssd_avg,
        "hrv_method": "RMSSD_mean" if hrv_rmssd_avg is not None else ("Zepp_sleep_summary" if sleep_hrv is not None else None),
        "hrv_source": "HRVRMSSD/real_data" if hrv_rmssd_avg is not None else ("readiness/watch_score.sleepHRV" if sleep_hrv is not None else None),
        "amostras_hrv_rmssd": len(hrv_rmssd),
        "rhr_sono_bpm": sleep_rhr,
        "spo2_media_pct": spo2_avg,
        "spo2_min_pct": spo2_min,
        "spo2_max_pct": spo2_max,
        "amostras_spo2": spo2_count,
        "spo2_odi_index": odi_values[-1] if odi_values else None,
        "spo2_osa_decrease_pct": osa_decrease_values[-1] if osa_decrease_values else None,
        "frequencia_respiratoria_rpm": respiratory_avg,
        "pressao_sistolica_mmhg": systolic_values[-1] if systolic_values else None,
        "pressao_diastolica_mmhg": diastolic_values[-1] if diastolic_values else None,
        "pai": pai,
        "pai_total": pai_total,
        "pai_diario": pai_daily,
        "pai_zonas": pai_zones,
        "readiness": readiness,
        "carga_diaria": load["carga_diaria"],
        "carga_acumulada": load["carga_acumulada"],
        "faixa_carga_min": load["faixa_carga_min"],
        "faixa_carga_max": load["faixa_carga_max"],
        "treinos_zepp_qtd": workout_count,
        "duracao_treinos_min": workout_duration,
        "amostras_estresse": _count_items_for_day(payloads["stress"], reference),
        "amostras_temperatura": _count_items_for_day(payloads["temperature"], reference),
        "temperatura_c": delta_temp_c,
        "skin_temp_delta_c": delta_temp_c,
        "desvio_temperatura_c": delta_temp_c,
        "body_battery_inicial": bb_init,
        "body_battery_final": bb_final,
        "body_battery_series": [(stamp.isoformat(), values, device) for stamp, values, device in battery_series],
        "all_day_stress": all_day_stress,
        "all_day_stress_samples": len(stress_series),
        "all_day_stress_summary": all_day_stress,
        "readiness_components": readiness_components,
        "all_day_stress_series": [(stamp.isoformat(), value, device) for stamp, value, device in stress_series],
        "hrv_rmssd_series": [(stamp.isoformat(), value, device) for stamp, value, device in hrv_series],
        "heart_rate_band_series": [(stamp.isoformat(), value, device) for stamp, value, device in band_hr_series],
        "heart_rate_event_series": [(stamp.isoformat(), value, device) for stamp, value, device in heart_rate_payload_series],
        "respiratory_rate_series": [(stamp.isoformat(), value, device) for stamp, value, device in respiratory_series],
        "heart_rate_series": ([(stamp.isoformat(), value, device) for stamp, value, device in band_hr_series]
                              if band_hr_series else [(stamp.isoformat(), value, device) for stamp, value, device in heart_rate_payload_series]),
        "sleep_score": sleep_score,
        "sleep_awakenings": sleep_awakenings,
        "vo2_max": vo2_details.get("vo2_max"),
        "vo2_max_measured_at": vo2_details.get("vo2_max_measured_at"),
        "vo2_max_modality": vo2_details.get("vo2_max_modality"),
        "vo2_max_run": vo2_details.get("vo2_max_run"),
        "vo2_max_walking": vo2_details.get("vo2_max_walking"),
        "status_dados": ". ".join(status_parts) + ".",
    }
