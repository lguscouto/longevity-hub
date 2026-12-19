"""Versioned readiness with fixed weights and decaying recent sleep debt."""
from __future__ import annotations

from datetime import date, timedelta
import math
from statistics import median

from longevidade.metrics.scoring import (
    _baseline,
    _confidence_label,
    _eligible_zepp_summary,
    _finite_number,
    _provenance,
    _quality,
    _result,
    classify_score,
    score_indicator,
)


NIGHTLY_SCORING_VERSION = "health-scoring@2.1.1"
SLEEP_WEIGHTS = {"duration": 0.50, "continuity": 0.30, "deep": 0.10, "rem": 0.10}
OBJECTIVE_WEIGHTS = {"sleep_composite": 35 / 90, "hrv_nightly": 30 / 90, "readiness_heart_rate": 25 / 90}
SLEEP_HISTORY_WINDOW_NIGHTS = 3
SLEEP_HISTORY_MAX_PENALTY = 8.0
STATUS_TEXT = {
    "missing": "Sem medição nesta data",
    "invalid": "Medição inválida ou fontes conflitantes",
    "coverage_unknown": "Cobertura não verificável",
    "insufficient_coverage": "Cobertura da noite insuficiente",
    "calibrating": "Referência pessoal em calibração",
    "target_missing": "Meta de sono indisponível",
}


def _unique_days(values: list[tuple[date, float]]) -> list[tuple[date, float]]:
    # A calendar day contributes at most once. Conflicting duplicates cannot
    # establish a trustworthy reference for that day.
    by_day: dict[date, set[float]] = {}
    for key, value in values:
        if _finite_number(value) is not None:
            by_day.setdefault(key, set()).add(value)
    return [(key, next(iter(items))) for key, items in by_day.items() if len(items) == 1]


def _reference(day: date, values: list[tuple[date, float]]) -> dict:
    unique = _unique_days([(key, value) for key, value in values if day - timedelta(days=30) <= key < day])
    recent = sum(day - timedelta(days=7) <= key < day for key, _ in unique)
    month = [v for _, v in unique]
    fortnight = [v for key, v in unique if day - timedelta(days=14) <= key]
    selected, window, minimum = (month, 30, 18) if len(month) >= 18 else (fortnight, 14, 9)
    baseline = _baseline(selected, window, minimum)
    baseline.update({
        "recent_valid_days": recent, "required_recent_days": 3,
        "primary_valid_days": len(month), "primary_required_days": 18,
        "kind": "principal" if window == 30 else "provisional",
    })
    if recent < 3:
        baseline["status"] = "baseline_insufficient"
    return baseline


def _result_v2(key: str, label: str, value: float | None, unit: str, **kwargs) -> dict:
    if kwargs.get("score") is not None:
        kwargs["score"] = max(0.0, min(100.0, kwargs["score"]))
    result = _result(key, value, unit, **kwargs)
    return {**result, "label": label, "method_version": NIGHTLY_SCORING_VERSION}


def _circadian_minutes(stamp: str) -> float:
    return int(stamp[11:13]) * 60 + int(stamp[14:16])


def _regularity(night: dict, history: list[dict], day: date) -> dict:
    last_week = [r["sleep_night"] for r in history if r.get("sleep_night") and
                 (day - timedelta(days=7)).isoformat() <= r["date_ref"] < day.isoformat()]
    result = {"valid_nights": len(last_week), "required_nights": 3, "window_days": 7}
    if len(last_week) >= 3:
        for key, field in (("start_local", "onset_variation_minutes"), ("end_local", "wake_variation_minutes")):
            today = _circadian_minutes(night[key])
            distances = [abs((_circadian_minutes(row[key]) - today + 720) % 1440 - 720) for row in last_week]
            result[field] = round(median(distances))
    return result


def _stage_result(night: dict, history: list[dict], day: date, stage: str) -> dict:
    key = f"{stage}_minutes"
    total, value = night["sleep_minutes"], night[key]
    if value is None or not total:
        return {"value": value, "score": None, "status": "missing"}
    portion = value / total * 100
    device = night.get("device_id")
    if not device:
        return {"value": value, "share_pct": round(portion, 1), "score": None, "status": "coverage_unknown"}
    candidates = []
    for row in history:
        prev = row.get("sleep_night") or {}
        if prev.get("device_id") == device and prev.get("sleep_minutes") and prev.get(key) is not None:
            candidates.append((date.fromisoformat(row["date_ref"]), prev[key] / prev["sleep_minutes"] * 100))
    baseline = _reference(day, candidates)
    score = None
    if baseline["status"] == "ok":
        distance = abs(portion - baseline["median"])
        scale = max(1.4826 * baseline["mad"], 5.0)
        score = max(0.0, 90 - 12 * max(0.0, distance / scale - 1))
    return {
        "value": value, "share_pct": round(portion, 1), "score": score, "baseline": baseline,
        "status": "eligible" if score is not None else "calibrating",
    }


def _sleep_duration_score(total_minutes: float | None, target_hours: float | None) -> float | None:
    if total_minutes is None or target_hours is None or not 4 <= target_hours <= 14:
        return None
    ratio = min(max(0.0, total_minutes / (target_hours * 60)), 1.0)
    linear_score = 85 * ratio
    # A small shortfall remains gradual; severe shortfalls below 80% of target
    # receive a nonlinear dose-response penalty. This is an experimental Hub
    # heuristic, not a clinical threshold or a published vendor formula.
    return linear_score if ratio >= 0.80 else linear_score * (ratio / 0.80) ** 2


def _score_sleep(row: dict, history: list[dict], day: date, target: float | None, adult_age: int | None) -> dict:
    night = row.get("sleep_night")
    if not night:
        provenance = _provenance(row, "sleep_minutes")
        return _result_v2("sleep_composite", "Sono", row.get("sleep_minutes"), "min",
                          status="coverage_unknown" if row.get("sleep_minutes") is not None else "missing",
                          source=provenance.get("source"), method=provenance.get("method"))
    total, awake = night["sleep_minutes"], night["waso_minutes"]
    target_valid = target is not None and 4 <= target <= 14
    duration = _sleep_duration_score(total, target) if target_valid else None
    continuity = None if awake is None else max(0.0, 100 - 0.75 * min(awake, 20) - 1.25 * max(0, awake - 20))
    parts = {
        "duration": {"value": total, "score": duration, "status": (
            "missing" if total is None else "eligible" if duration is not None else "target_missing"
        ), "formula": "acute_short_sleep_curve@1"},
        "continuity": {"value": awake, "score": continuity, "status": "eligible" if continuity is not None else "missing"},
        "deep": _stage_result(night, history, day, "deep"),
        "rem": _stage_result(night, history, day, "rem"),
    }
    for key, weight in SLEEP_WEIGHTS.items():
        parts[key]["weight"] = weight
    missing = [v["status"] for v in parts.values() if v["score"] is None]
    score = None if missing else sum(parts[k]["score"] * weight for k, weight in SLEEP_WEIGHTS.items())
    confidence = 59 if score is not None and any(
        p.get("baseline", {}).get("kind") == "provisional" for p in parts.values()
    ) else 65 if score is not None else 0
    result = _result_v2(
        "sleep_composite", "Sono", total, "min", status=missing[0] if missing else "eligible",
        score=score, confidence=_confidence_label(confidence), confidence_index=confidence,
        source="Zepp", method="zepp_sleep_composite@2",
        reference={"type": "personal_target", "value": target * 60, "unit": "min"} if target_valid else None,
    )
    result.update({
        "sleep_components": parts,
        "sleep_context": {
            "start_local": night["start_local"], "end_local": night["end_local"],
            "light_minutes": night.get("light_minutes"),
            "awakenings": night["awakenings"], "zepp_score": night["zepp_score"],
            "long_awakenings": night.get("long_awakenings"),
            "latency_minutes": night["latency_minutes"], "efficiency_pct": night["efficiency_pct"],
            "adult_reference_applicable": adult_age is not None and 18 <= adult_age <= 60,
            "adult_duration_context": target_valid and target < 7 and adult_age is not None and 18 <= adult_age <= 60,
        },
        "regularity": _regularity(night, history, day),
        "metric_provenance": {
            "source": "Zepp", "method": "zepp_sleep_episode", "device_id": night.get("device_id"),
            "quality_status": "wearable_estimate", "episode_id": night["id"],
        },
    })
    return result


def _sleep_history_adjustment(history: list[dict], day: date, target_hours: float | None) -> dict:
    """Score only the two prior calendar nights; the current night is scored once."""
    if target_hours is None or not 4 <= target_hours <= 14:
        return {
            "status": "target_missing", "method": "sleep_debt_decay@1",
            "window_nights": SLEEP_HISTORY_WINDOW_NIGHTS, "prior_days": SLEEP_HISTORY_WINDOW_NIGHTS - 1,
            "observed_nights": 0, "short_nights": 0, "consecutive_short_nights": 0,
            "weighted_deficit_minutes": 0, "penalty_points": 0.0,
            "current_night_excluded": True, "observations": [],
        }

    target_minutes = target_hours * 60
    indexed = {str(row.get("date_ref")): row for row in history if row.get("date_ref")}
    by_age: dict[int, dict] = {}
    observations = []
    weighted_deficit = 0.0
    for age in range(1, SLEEP_HISTORY_WINDOW_NIGHTS):
        expected_day = day - timedelta(days=age)
        row = indexed.get(expected_day.isoformat()) or {}
        night = row.get("sleep_night") or {}
        minutes = _finite_number(night.get("sleep_minutes"))
        if minutes is None or not 0 < minutes <= 1080:
            continue
        deficit = max(0.0, target_minutes - minutes)
        weight = (SLEEP_HISTORY_WINDOW_NIGHTS - age) / SLEEP_HISTORY_WINDOW_NIGHTS
        by_age[age] = {"minutes": minutes, "deficit_minutes": deficit}
        weighted_deficit += deficit * weight
        observations.append({
            "date_ref": expected_day.isoformat(), "sleep_minutes": round(minutes, 1),
            "days_before_date": age, "deficit_minutes": round(deficit, 1), "weight": round(weight, 6),
        })

    consecutive_short = 0
    for age in range(1, SLEEP_HISTORY_WINDOW_NIGHTS):
        observation = by_age.get(age)
        if observation is None or observation["deficit_minutes"] <= 0:
            break
        consecutive_short += 1

    penalty = round(min(SLEEP_HISTORY_MAX_PENALTY, weighted_deficit / 60), 2)
    return {
        "status": "available" if observations else "no_observations",
        "method": "sleep_debt_decay@1",
        "window_nights": SLEEP_HISTORY_WINDOW_NIGHTS,
        "prior_days": SLEEP_HISTORY_WINDOW_NIGHTS - 1,
        "target_minutes": round(target_minutes),
        "observed_nights": len(observations),
        "short_nights": sum(item["deficit_minutes"] > 0 for item in by_age.values()),
        "consecutive_short_nights": consecutive_short,
        "weighted_deficit_minutes": round(weighted_deficit, 1),
        "penalty_points": penalty,
        "max_penalty_points": SLEEP_HISTORY_MAX_PENALTY,
        "current_night_excluded": True,
        "observations": observations,
    }


def heart_observations(row: dict) -> dict[str, dict]:
    night = row.get("sleep_night") or {}
    observations = {}
    night_mean = night.get("heart_rate")
    if night_mean and night_mean.get("status") != "missing":
        observations["sleep_mean"] = night_mean
    value = _finite_number(row.get("rhr_bpm"))
    provenance = _provenance(row, "rhr_bpm")
    method = provenance.get("method")
    if value is not None and 20 <= value <= 250 and method:
        verified = _quality(row, "rhr_bpm")[1] > 0
        if method == "awake_resting" and verified:
            observations["awake_resting"] = {**provenance, "value": value, "status": "eligible"}
        elif method.startswith("zepp_") and method != "zepp_daily_summary":
            valid = verified or _eligible_zepp_summary(row, "rhr_bpm")
            observations["manufacturer"] = {
                **provenance, "value": value, "status": "eligible" if valid else "coverage_unknown",
            }
    return observations


def _score_physiology(
    key: str, label: str, current: dict, history: list[tuple[date, dict]], day: date, *, rmssd: bool,
) -> dict:
    value = _finite_number(current.get("value"))
    status = current.get("status", "missing")
    baseline = None
    score = deviation = trend = shift = None
    confidence = 0
    persistent = False
    if status == "eligible":
        identity_known = bool(current.get("source") and current.get("method") and (
            current.get("device_id") or (
                current.get("source") == "Manual" and current.get("method") == "awake_resting"
            )
        ))
        if value is None or value <= 0 or (not rmssd and not 20 <= value <= 250):
            status = "invalid"
        elif not identity_known:
            status = "coverage_unknown"
        else:
            axes = ("source", "method", "device_id")
            comparable = _unique_days([
                (when, float(obs["value"])) for when, obs in history
                if obs.get("status") == "eligible"
                and (number := _finite_number(obs.get("value"))) is not None
                and (number > 0 if rmssd else 20 <= number <= 250)
                and all(obs.get(axis) == current.get(axis) for axis in axes)
            ])
            transformed = [(when, math.log(x) if rmssd else x) for when, x in comparable]
            baseline = _reference(day, transformed)
            if baseline["status"] != "ok":
                status = "calibrating"
                if rmssd:
                    for field in ("median", "mad", "p16", "p84"):
                        baseline[field] = None
            else:
                recent = [x for when, x in comparable if day - timedelta(days=7) <= when < day]
                trend = median(recent)
                base = baseline["median"]
                if rmssd:
                    scale = max(1.4826 * baseline["mad"], math.log(1.10))
                    z = (math.log(value) - base) / scale
                    shift = "abaixo do habitual" if z < -1 else "acima do habitual" if z > 1 else "dentro do habitual"
                    score = 85 - 20 * max(0.0, -z - 1) - 8 * max(0.0, z - 2)
                    baseline["median"] = math.exp(base)
                    deviation = (value / baseline["median"] - 1) * 100
                    baseline.update({"scale": "lnRMSSD", "center_ms": round(baseline["median"], 1)})
                    for field in ("p16", "p84"):
                        baseline[field] = math.exp(baseline[field])
                else:
                    deviation = value - base
                    shift = (
                        "abaixo do habitual" if deviation < -5 else "próxima do habitual" if deviation <= 3 else
                        "levemente elevada" if deviation <= 5 else "elevada" if deviation <= 10 else "muito acima do habitual"
                    )
                    score = 85 - 4 * max(0.0, deviation - 3) - 2 * max(0.0, -deviation - 5)
                    by_day = dict(comparable)
                    persistent = deviation > 3 and all(
                        by_day.get(day - timedelta(days=i), base) > base + 3 for i in (1, 2)
                    )
                coverage = _finite_number(current.get("coverage_pct"))
                if coverage is not None:
                    coverage = min(100, max(0, coverage))
                confidence = 60 + 14 * (coverage - 70) / 30 if coverage is not None else 65
                if current.get("signal_quality") == "unknown" or (
                    coverage is None and current.get("quality_status") in {"not_verifiable", "unverified", "low"}
                ):
                    confidence = min(confidence, 59)
                if baseline["kind"] == "provisional":
                    confidence = min(confidence, 59)
    result = _result_v2(
        key, label, value, "ms" if rmssd else "bpm", status=status, score=score,
        confidence=_confidence_label(confidence), confidence_index=confidence, baseline=baseline,
        delta_pct=deviation if rmssd else None, source=current.get("source"), method=current.get("method"),
    )
    result.update({
        "personal_status": shift, "recent_reference": round(trend, 1) if trend is not None else None,
        "delta_bpm": round(deviation, 1) if not rmssd and deviation is not None else None,
        "sustained_elevation": persistent,
        "metric_provenance": {k: current[k] for k in (
            "source", "method", "device_id", "quality_status", "signal_quality",
            "sample_count", "coverage_pct", "max_gap_minutes",
        ) if k in current},
    })
    return result


def score_nightly_indicator(
    key: str, row: dict, history: list[dict], day: date, target: float | None, adult_age: int | None = None,
) -> dict:
    if key == "sleep_composite":
        return _score_sleep(row, history, day, target, adult_age)
    if key == "hrv_nightly":
        current = (row.get("sleep_night") or {}).get("rmssd", {})
        result = _score_physiology(
            key, "VFC · RMSSD noturno", current,
            [(date.fromisoformat(r["date_ref"]), (r.get("sleep_night") or {}).get("rmssd", {})) for r in history],
            day, rmssd=True,
        )
        daily_value = _finite_number(row.get("hrv_ms"))
        if daily_value is not None and result["value"] is None:
            result["daily_measurement"] = {"value": daily_value, "method": row.get("hrv_method")}
            if result["status"] == "missing":
                result["status"] = "coverage_unknown"
        return result
    current = heart_observations(row)
    labels = {"sleep_mean": "FC média na janela de sono", "manufacturer": "FC estimada pela Zepp", "awake_resting": "FC em repouso acordado"}
    previous = [(date.fromisoformat(r["date_ref"]), heart_observations(r)) for r in history]
    comparison = {}
    for series, label in labels.items():
        obs = current.get(series, {})
        item = _score_physiology(key, label, obs, [(d, v.get(series, {})) for d, v in previous], day, rmssd=False)
        if series == "awake_resting" and item["value"] is not None and obs.get("status") == "eligible":
            bpm = item["value"]
            item["aha_context"] = "abaixo da faixa geral" if bpm < 60 else "acima da faixa geral" if bpm > 100 else "dentro da faixa geral"
        comparison[series] = item
    preferred = next(
        (series for series in ("sleep_mean", "manufacturer", "awake_resting") if comparison[series]["score"] is not None),
        next((series for series in ("sleep_mean", "manufacturer", "awake_resting")
              if comparison[series]["value"] is not None), "sleep_mean"),
    )
    # Keep the selected observation separate from its comparison map. Reusing
    # the same dict here would make `result["cardiovascular"][preferred]`
    # point back to `result` and create a circular API payload.
    result = dict(comparison[preferred])
    result["cardiovascular"] = comparison
    return result


def build_nightly_readiness(
    row: dict | None, history: list[dict], checkin: dict | None, *, date_ref: date,
    sleep_target_hours: float | None, adult_age: int | None = None,
) -> dict:
    metric = row or {}
    target = _finite_number(sleep_target_hours)
    indicators = {key: score_nightly_indicator(key, metric, history, date_ref, target, adult_age) for key in OBJECTIVE_WEIGHTS}
    for key in ("sleep_minutes", "hrv_ms", "rhr_bpm", "respiratory_rate_rpm"):
        indicators[key] = score_indicator(key, row, history, date_ref=date_ref, sleep_target_hours=target, allow_zepp_summary=True)
    perceived = _finite_number((checkin or {}).get("readiness_self_score"))
    if perceived is None:
        perceived = _finite_number((checkin or {}).get("energy_score"))
    if perceived is not None and not 1 <= perceived <= 5:
        perceived = None
    indicators["energy_perceived"] = _result_v2(
        "energy_perceived", "Disposição percebida", perceived, "1–5",
        status="eligible" if perceived is not None else "missing",
        source="Check-in" if perceived is not None else None,
    )
    components = [
        {"metric_key": key, "weight": weight, "score": indicators[key]["score"], "confidence_index": indicators[key]["confidence_index"]}
        for key, weight in OBJECTIVE_WEIGHTS.items() if indicators[key]["score"] is not None
    ]
    complete = len(components) == len(OBJECTIVE_WEIGHTS)
    sleep_history = _sleep_history_adjustment(history, date_ref, target)
    weighted_score = sum(c["weight"] * c["score"] for c in components)
    score = math.floor(max(0.0, weighted_score - sleep_history["penalty_points"]) + 0.5) if complete else None
    confidence = min(c["confidence_index"] for c in components) if complete else 0
    classification = classify_score(score)
    factors = []
    for component in components:
        key = component["metric_key"]
        indicator = indicators[key]
        shift = indicator.get("personal_status")
        label = indicator["label"]
        if shift:
            label = f"{label} · {shift}"
        adverse_trend = shift == "abaixo do habitual" if key == "hrv_nightly" else (
            key == "readiness_heart_rate" and (
                (indicator.get("delta_bpm") or 0) > 3 or indicator.get("sustained_elevation")
            )
        )
        atypical_without_bonus = (
            key == "hrv_nightly" and shift == "acima do habitual"
        ) or (
            key == "readiness_heart_rate" and (indicator.get("delta_bpm") or 0) < -5
        )
        factors.append({
            "metric": key, "label": label, "contribution": round(component["weight"] * component["score"], 1),
            "impact": (
                "negative" if adverse_trend or component["score"] < 75
                else "neutral" if atypical_without_bonus else "positive"
            ),
            "change_pct": indicator.get("delta_pct"),
        })
    sleep_duration = indicators["sleep_composite"].get("sleep_components", {}).get("duration", {})
    current_sleep_minutes = _finite_number(sleep_duration.get("value"))
    sleep_target_minutes = target * 60 if target is not None and 4 <= target <= 14 else None
    current_sleep_below_target = (
        current_sleep_minutes is not None and sleep_target_minutes is not None
        and current_sleep_minutes < sleep_target_minutes
    )
    penalty_text = f"{sleep_history['penalty_points']:.2f}".replace(".", ",")
    if complete and sleep_history["penalty_points"] > 0:
        short_nights = sleep_history["short_nights"]
        night_label = "noite" if short_nights == 1 else "noites"
        factors.append({
            "metric": "sleep_history",
            "label": f"Déficit de sono recente ({short_nights} {night_label} abaixo da meta)",
            "contribution": -sleep_history["penalty_points"],
            "impact": "negative",
            "change_pct": None,
        })

    if score is None:
        action = "Consulte os sinais disponíveis enquanto a prontidão está em calibração."
    elif current_sleep_below_target and sleep_history["consecutive_short_nights"] > 0:
        streak = sleep_history["consecutive_short_nights"] + 1
        streak_label = "noite consecutiva" if streak == 1 else "noites consecutivas"
        action = (
            f"Foram observadas {streak} {streak_label} abaixo da sua meta de sono. "
            f"O histórico recente reduz a prontidão em {penalty_text} pontos. "
            "Priorize uma oportunidade adequada de sono e ajuste as atividades conforme sua disposição."
        )
    elif current_sleep_below_target and sleep_history["penalty_points"] > 0:
        observed_night_label = "noite registrada" if sleep_history["observed_nights"] == 1 else "noites registradas"
        short_night_verb = "ficou" if sleep_history["short_nights"] == 1 else "ficaram"
        action = (
            f"A duração do sono ficou abaixo da meta. Nos últimos {SLEEP_HISTORY_WINDOW_NIGHTS} dias, "
            f"{sleep_history['short_nights']} de {sleep_history['observed_nights']} {observed_night_label} "
            f"{short_night_verb} abaixo da meta; esse histórico reduz a prontidão em {penalty_text} pontos. "
            "Reserve mais tempo para dormir e ajuste as atividades conforme sua disposição."
        )
    elif current_sleep_below_target:
        action = "A duração do sono ficou abaixo da sua meta. Considere reservar mais tempo para dormir e adaptar a intensidade das atividades à sua disposição."
    elif sleep_history["penalty_points"] > 0:
        action = (
            f"A noite atual atingiu sua meta de sono. O déficit de noites anteriores ainda reduz a prontidão em "
            f"{penalty_text} pontos; esse efeito diminui nos próximos dias se as noites seguintes também atingirem a meta."
        )
    elif any(factor["impact"] == "negative" for factor in factors):
        action = "Considere uma rotina mais leve se também se sentir menos disposto. Observe se os sinais voltam ao padrão habitual nos próximos dias."
    else:
        action = "Os componentes estão em faixas favoráveis do Hub. Use sua disposição para ajustar a intensidade das atividades do dia."
    return {
        "date_ref": date_ref.isoformat(), "score": score, "classification": classification,
        "label": classification or "Em calibração",
        "state": "insufficient_data" if score is None else "recover" if score < 60 else "moderate" if score < 75 else "optimal",
        "confidence": _confidence_label(confidence), "confidence_index": confidence,
        "coverage": {"objective_components": len(components), "objective_weight": round(sum(c["weight"] for c in components), 4),
                     "status": "complete" if complete else "partial" if components else "insufficient"},
        "components": components, "indicators": indicators, "factors": factors,
        "sleep_history": sleep_history,
        "limitations": [
            f"{indicators[key]['label']}: {STATUS_TEXT.get(indicators[key]['status'], indicators[key]['status'])}."
            for key in OBJECTIVE_WEIGHTS if indicators[key]["score"] is None
        ],
        "missing_signals": [key for key in OBJECTIVE_WEIGHTS if indicators[key]["score"] is None],
        "primary_action": action,
        "method_version": NIGHTLY_SCORING_VERSION,
    }
