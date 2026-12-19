"""Versioned, experimental scoring for eligible daily health observations."""

from __future__ import annotations

import math
import re
import statistics
from datetime import date, datetime, timedelta
from typing import Any


SCORING_VERSION = "health-scoring@1.2.1"
DEFAULT_DAILY_STEP_GOAL = 8000
ZEPP_SUMMARY_EVIDENCE = "zepp_summary_unknown_coverage"
ZEPP_SUMMARY_CONFIDENCE_CAP = 59.0
_ZEPP_RHR_METHODS = {
    "zepp_heart_rate_resting",
    "zepp_readiness_sleep_rhr",
    "zepp_band_sleep_rhr",
}
_VERIFIED_QUALITY = {"high", "verified", "accepted"}
READINESS_WEIGHTS = {
    "sleep_minutes": 0.35,
    "hrv_ms": 0.30,
    "rhr_bpm": 0.25,
    "energy_perceived": 0.10,
}

CLASSIFICATIONS = (
    (90, "Excelente"),
    (75, "Boa"),
    (60, "Regular"),
    (40, "Baixa"),
    (0, "Muito baixa"),
)

_METRIC_LABELS = {
    "sleep_minutes": "Duração do sono",
    "hrv_ms": "VFC RMSSD",
    "rhr_bpm": "FC de repouso",
    "steps": "Passos",
    "respiratory_rate_rpm": "Frequência respiratória",
}


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def classify_score(score: float | None) -> str | None:
    if score is None:
        return None
    rounded = int(math.floor(score + 0.5))
    return next(label for threshold, label in CLASSIFICATIONS if rounded >= threshold)


def _baseline(values: list[float], window_days: int, minimum_days: int) -> dict[str, Any]:
    if len(values) < minimum_days:
        return {
            "status": "baseline_insufficient",
            "valid_days": len(values),
            "required_days": minimum_days,
            "median": None,
            "mad": None,
            "p16": None,
            "p84": None,
            "window_days": window_days,
        }
    median = statistics.median(values)
    deviations = [abs(value - median) for value in values]
    return {
        "status": "ok",
        "valid_days": len(values),
        "required_days": minimum_days,
        "median": median,
        "mad": statistics.median(deviations),
        "p16": _percentile(values, 0.16),
        "p84": _percentile(values, 0.84),
        "window_days": window_days,
    }

def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def _quality(metric: dict[str, Any], metric_key: str) -> tuple[str, float]:
    provenance = metric.get("metric_provenance")
    item = provenance.get(metric_key) if isinstance(provenance, dict) else None
    if not isinstance(item, dict):
        return "quality_unverified", 0.0
    status = str(item.get("quality_status") or "").lower()
    if status in {"unavailable", "invalid", "rejected", "stale", "incompatible"}:
        return status, 0.0
    if status in _VERIFIED_QUALITY:
        return status, 1.0
    if status in {"medium", "partial"}:
        return status, 0.7
    if status in {"low", "not_verifiable", "unverified"}:
        return "quality_unverified", 0.0
    return "quality_unverified", 0.0


def _provenance(metric: dict[str, Any] | None, metric_key: str) -> dict[str, Any]:
    if not metric:
        return {}
    values = metric.get("metric_provenance")
    item = values.get(metric_key) if isinstance(values, dict) else None
    return item if isinstance(item, dict) else {}


def _eligible_zepp_summary(metric: dict[str, Any], metric_key: str) -> bool:
    """Accept traceable sleep or resting HR summaries with unknown coverage."""
    item = _provenance(metric, metric_key)
    reference = item.get("original_reference")
    samples = _finite_number(item.get("sample_count"))
    if (
        item.get("source") != "Zepp"
        or item.get("quality_status") != "not_verifiable"
        or item.get("coverage_pct") is not None
        or item.get("warnings")
        or not isinstance(reference, str)
        or re.fullmatch(r"sha256:[0-9a-f]{64}", reference) is None
        or samples is None
        or samples < 1
    ):
        return False

    value = _finite_number(metric.get(metric_key))
    if value is None:
        return False
    if metric_key == "sleep_minutes":
        return item.get("method") == "zepp_daily_summary" and 30 <= value <= 1080
    if metric_key == "rhr_bpm":
        return bool(item.get("device_id")) and item.get("method") in _ZEPP_RHR_METHODS and 20 <= value <= 250
    return False


def _confidence_index(
    metric: dict[str, Any],
    metric_key: str,
    *,
    baseline: dict[str, Any] | None = None,
    current_day: bool = True,
) -> float:
    """Confidence is independent of the indicator score and reflects evidence."""
    provenance = _provenance(metric, metric_key)
    coverage = _finite_number(provenance.get("coverage_pct"))
    completeness = min(1.0, max(0.0, coverage / 100)) if coverage is not None else 0.5
    freshness = 1.0 if current_day else 0.5
    quality_status, quality = _quality(metric, metric_key)
    if quality_status in {"medium", "partial"}:
        quality = 0.5
    dimensions = [(0.30, completeness), (0.25, freshness), (0.25, quality)]
    if baseline is not None:
        baseline_quality = 1.0 if baseline.get("window_days") == 30 else 0.5
        dimensions.append((0.20, baseline_quality))
    denominator = sum(weight for weight, _ in dimensions)
    return 100 * sum(weight * value for weight, value in dimensions) / denominator


def _result(
    metric_key: str,
    value: float | None,
    unit: str,
    *,
    status: str,
    reason: str | None = None,
    score: float | None = None,
    confidence: str = "unavailable",
    confidence_index: float = 0.0,
    baseline: dict[str, Any] | None = None,
    delta_pct: float | None = None,
    reference: dict[str, Any] | None = None,
    source: str | None = None,
    method: str | None = None,
    score_evidence: str | None = None,
) -> dict[str, Any]:
    return {
        "metric_key": metric_key,
        "label": _METRIC_LABELS.get(metric_key, metric_key),
        "value": value,
        "unit": unit,
        "status": status,
        "reason": reason,
        "score": None if score is None else round(min(100.0, max(0.0, score)), 1),
        "classification": classify_score(score),
        "confidence": confidence,
        "confidence_index": round(confidence_index, 1),
        "baseline": baseline,
        "delta_pct": None if delta_pct is None else round(delta_pct, 1),
        "reference": reference,
        "source": source,
        "method": method,
        "score_evidence": score_evidence,
        "method_version": SCORING_VERSION,
    }


def _confidence_label(index: float) -> str:
    if index >= 80:
        return "high"
    if index >= 60:
        return "medium"
    if index > 0:
        return "low"
    return "unavailable"


def _historical_values(
    history: list[dict[str, Any]],
    metric_key: str,
    start_date: date,
    end_date: date,
    method: str | None = None,
    metric: dict[str, Any] | None = None,
    allow_zepp_summary: bool = False,
) -> list[float]:
    values: dict[date, set[float]] = {}
    current_provenance = _provenance(metric, metric_key)
    if not current_provenance.get("source") or not current_provenance.get("method"):
        return []
    if not current_provenance.get("device_id") and not (
        current_provenance.get("source") == "Manual" and current_provenance.get("method") == "awake_resting"
    ):
        return []
    for item in history:
        try:
            day = date.fromisoformat(str(item.get("date_ref")))
        except ValueError:
            continue
        if not start_date <= day <= end_date:
            continue
        value = _finite_number(item.get(metric_key))
        if value is None:
            continue
        if ((metric_key == "hrv_ms" and value <= 0)
                or (metric_key == "rhr_bpm" and not 20 <= value <= 250)
                or (metric_key == "respiratory_rate_rpm" and not 4 <= value <= 60)):
            continue
        if metric_key == "hrv_ms" and method:
            historical_method = item.get("hrv_method")
            if historical_method != method:
                continue
        provenance = _provenance(item, metric_key)
        status = str(provenance.get("quality_status") or "").lower()
        if status not in _VERIFIED_QUALITY and not (
            allow_zepp_summary and _eligible_zepp_summary(item, metric_key)
        ):
            continue
        if all(current_provenance.get(key) == provenance.get(key) for key in ("source", "method", "device_id")):
            values.setdefault(day, set()).add(value)
    return [next(iter(values[day])) for day in sorted(values) if len(values[day]) == 1]


def score_indicator(
    metric_key: str,
    metric: dict[str, Any] | None,
    history: list[dict[str, Any]],
    *,
    date_ref: date,
    sleep_target_hours: float | None = None,
    steps_target: float | None = None,
    steps_target_source: str | None = None,
    allow_zepp_summary: bool = False,
) -> dict[str, Any]:
    """Score one metric with its own method and explicit eligibility state."""
    if not metric:
        return _result(metric_key, None, "", status="no_observation", reason="no_observation")

    unit = {
        "sleep_minutes": "min",
        "hrv_ms": "ms",
        "rhr_bpm": "bpm",
        "steps": "passos",
        "respiratory_rate_rpm": "rpm",
    }.get(metric_key, "")
    value = _finite_number(metric.get(metric_key))
    source = _provenance(metric, metric_key).get("source") or metric.get("source")
    quality_status, quality_index = _quality(metric, metric_key)
    quality = 0.0 if quality_index == 0 else quality_index
    if value is None:
        return _result(
            metric_key, None, unit, status="no_observation", reason="no_observation",
            confidence="unavailable", source=source,
        )

    uses_summary = (
        allow_zepp_summary
        and metric.get("date_ref") == date_ref.isoformat()
        and _eligible_zepp_summary(metric, metric_key)
    )
    if quality == 0 and not uses_summary:
        return _result(
            metric_key, value, unit, status=quality_status, reason=quality_status,
            confidence="unavailable", source=source,
        )

    if metric_key == "sleep_minutes":
        if not 30 <= value <= 1080:
            return _result(metric_key, value, unit, status="invalid_value", reason="invalid_value", source=source)
        target = _finite_number(sleep_target_hours)
        if target is None or not 4 <= target <= 14:
            return _result(
                metric_key, value, unit, status="personal_target_missing",
                reason="personal_target_missing", source=source,
            )
        score = min(100.0, value / (target * 60) * 100)
        confidence = _confidence_index(metric, metric_key)
        if uses_summary:
            confidence = min(confidence, ZEPP_SUMMARY_CONFIDENCE_CAP)
        return _result(
            metric_key, value, unit, status="scored", score=score,
            confidence=_confidence_label(confidence), confidence_index=confidence,
            reference={"type": "personal_target", "value": target * 60, "unit": unit},
            source=source, method="personal_sleep_duration_target@1",
            score_evidence=ZEPP_SUMMARY_EVIDENCE if uses_summary else None,
        )

    if metric_key == "steps":
        target = _finite_number(steps_target)
        if value < 0:
            return _result(metric_key, value, unit, status="invalid_value", reason="invalid_value", source=source)
        if target is None or target <= 0:
            return _result(
                metric_key, value, unit, status="personal_target_missing",
                reason="personal_target_missing", source=source,
            )
        score = min(100.0, value / target * 100)
        confidence = _confidence_index(metric, metric_key)
        return _result(
            metric_key, value, unit, status="scored", score=score,
            confidence=_confidence_label(confidence), confidence_index=confidence,
            reference={"type": "daily_target", "value": target, "unit": unit, "source": steps_target_source},
            source=source, method="steps_goal_adherence@1",
        )

    if metric_key == "hrv_ms":
        method = str(metric.get("hrv_method") or "")
        if method not in {"RMSSD_mean", "RMSSD", "rmssd_ms"}:
            return _result(
                metric_key, value, unit, status="incompatible_method",
                reason="incompatible_method", source=source, method=method or None,
            )
        if value <= 0:
            return _result(metric_key, value, unit, status="invalid_value", reason="invalid_value", source=source, method=method)
        transformed = math.log(value)
        day_before = date_ref - timedelta(days=1)
        last_week = _historical_values(history, metric_key, date_ref - timedelta(days=7), day_before, method, metric)
        fallback_values = _historical_values(history, metric_key, date_ref - timedelta(days=14), day_before, method, metric)
        values_30 = _historical_values(history, metric_key, date_ref - timedelta(days=30), day_before, method, metric)
        if len(values_30) >= 18 and len(last_week) >= 3:
            window, minimum, selected = 30, 18, values_30
        else:
            window, minimum, selected = 14, 9, fallback_values
        baseline = _baseline([math.log(value) for value in selected], window, minimum)
        baseline["recent_valid_days"] = len(last_week)
        baseline["required_recent_days"] = 3
        if len(last_week) < 3:
            baseline["status"] = "baseline_insufficient"
        baseline["median"] = None if baseline["median"] is None else round(math.exp(baseline["median"]), 2)
        baseline["p16"] = None if baseline["p16"] is None else round(math.exp(baseline["p16"]), 2)
        baseline["p84"] = None if baseline["p84"] is None else round(math.exp(baseline["p84"]), 2)
        if baseline["status"] != "ok":
            return _result(
                metric_key, value, unit, status="baseline_insufficient",
                reason="baseline_insufficient", baseline=baseline,
                source=source, method=method,
            )
        selected_log = [math.log(item) for item in selected]
        log_median = statistics.median(selected_log)
        mad = statistics.median(abs(item - log_median) for item in selected_log)
        z_score = (transformed - log_median) / max(1.4826 * mad, math.log(1.10))
        score = 90 + 20 * min(z_score + 0.5, 0) if z_score < -0.5 else 90 + min(5.0, z_score / 2 * 5)
        delta = (value - math.exp(log_median)) / math.exp(log_median) * 100
        confidence = _confidence_index(metric, metric_key, baseline=baseline)
        return _result(
            metric_key, value, unit, status="scored", score=score,
            confidence=_confidence_label(confidence), confidence_index=confidence,
            baseline=baseline, delta_pct=delta, source=source, method=method,
        )

    if metric_key == "rhr_bpm":
        if not 20 <= value <= 250:
            return _result(metric_key, value, unit, status="invalid_value", reason="invalid_value", source=source)
        day_before = date_ref - timedelta(days=1)
        values_by_window = {
            days: _historical_values(
                history, metric_key, date_ref - timedelta(days=days), day_before,
                metric=metric, allow_zepp_summary=uses_summary,
            )
            for days in (7, 14, 30)
        }
        last_week, values_14, values_30 = (values_by_window[days] for days in (7, 14, 30))
        if len(values_30) >= 18 and len(last_week) >= 3:
            window, minimum, selected = 30, 18, values_30
        else:
            window, minimum, selected = 14, 9, values_14
        baseline = _baseline(selected, window, minimum)
        baseline["recent_valid_days"] = len(last_week)
        baseline["required_recent_days"] = 3
        if len(last_week) < 3:
            baseline["status"] = "baseline_insufficient"
        if baseline["status"] != "ok":
            return _result(
                metric_key, value, unit, status="baseline_insufficient",
                reason="baseline_insufficient", baseline=baseline, source=source,
            )
        scale = max(1.4826 * baseline["mad"], 3.0)
        z_score = (value - baseline["median"]) / scale
        score = 90 - 20 * max(z_score - 0.5, 0) - 10 * max(-z_score - 2, 0)
        delta = (value - baseline["median"]) / baseline["median"] * 100 if baseline["median"] else None
        confidence = _confidence_index(metric, metric_key, baseline=baseline)
        if uses_summary:
            confidence = min(confidence, ZEPP_SUMMARY_CONFIDENCE_CAP)
        return _result(
            metric_key, value, unit, status="scored", score=score,
            confidence=_confidence_label(confidence), confidence_index=confidence,
            baseline=baseline, delta_pct=delta, source=source,
            method="rhr_personal_median_mad@1",
            score_evidence=ZEPP_SUMMARY_EVIDENCE if uses_summary else None,
        )

    if metric_key == "respiratory_rate_rpm":
        if not 4 <= value <= 60:
            return _result(metric_key, value, unit, status="invalid_value", reason="invalid_value", source=source)
        day_before = date_ref - timedelta(days=1)
        recent = _historical_values(history, metric_key, date_ref - timedelta(days=7), day_before, metric=metric)
        selected = _historical_values(history, metric_key, date_ref - timedelta(days=30), day_before, metric=metric)
        window, minimum = 30, 18
        if len(selected) < minimum or len(recent) < 3:
            selected = _historical_values(history, metric_key, date_ref - timedelta(days=14), day_before, metric=metric)
            window, minimum = 14, 9
        baseline = _baseline(selected, window, minimum)
        baseline["recent_valid_days"] = len(recent)
        baseline["required_recent_days"] = 3
        if len(recent) < 3:
            baseline["status"] = "baseline_insufficient"
        if baseline["status"] != "ok":
            return _result(
                metric_key, value, unit, status="baseline_insufficient",
                reason="baseline_insufficient", baseline=baseline, source=source,
            )
        scale = max(1.4826 * baseline["mad"], 1.0)
        z_score = (value - baseline["median"]) / scale
        score = 95 - 20 * max(abs(z_score) - 0.75, 0)
        confidence = _confidence_index(metric, metric_key, baseline=baseline)
        delta = (value - baseline["median"]) / baseline["median"] * 100 if baseline["median"] else None
        return _result(
            metric_key, value, unit, status="scored", score=score,
            confidence=_confidence_label(confidence), confidence_index=confidence,
            baseline=baseline, delta_pct=delta, source=source,
            method="respiratory_rate_personal_median_mad@1",
        )

    return _result(metric_key, value, unit, status="not_scored", reason="method_not_implemented", source=source)


def build_daily_readiness(
    metric: dict[str, Any] | None,
    history: list[dict[str, Any]],
    checkin: dict[str, Any] | None,
    *,
    date_ref: date,
    sleep_target_hours: float | None,
    steps_target: float | None = DEFAULT_DAILY_STEP_GOAL,
) -> dict[str, Any]:
    """Compose an experimental readiness score from eligible individual scores."""
    indicators = {
        metric_key: score_indicator(
            metric_key,
            metric,
            history,
            date_ref=date_ref,
            sleep_target_hours=sleep_target_hours,
            steps_target=steps_target,
            allow_zepp_summary=True,
        )
        for metric_key in ("sleep_minutes", "hrv_ms", "rhr_bpm", "respiratory_rate_rpm")
    }
    perceived = None
    perceived_method = "daily_energy_checkin@1"
    if checkin:
        perceived = _finite_number(checkin.get("readiness_self_score"))
        if perceived is not None:
            perceived_method = "readiness_self_checkin@1"
        else:
            perceived = _finite_number(checkin.get("energy_score"))
    if perceived is None or not 1 <= perceived <= 5:
        indicators["energy_perceived"] = _result(
            "energy_perceived", perceived, "1–5",
            status="no_observation", reason="no_observation",
        )
    else:
        score = 25 * (perceived - 1)
        indicators["energy_perceived"] = _result(
            "energy_perceived", perceived, "1–5",
            status="scored", score=score, confidence="medium",
            confidence_index=60.0, method=perceived_method,
            source="Check-in",
        )

    components = []
    for key, weight in READINESS_WEIGHTS.items():
        indicator = indicators[key]
        if indicator["score"] is None:
            continue
        components.append({
            "metric_key": key,
            "weight": weight,
            "score": indicator["score"],
            "confidence_index": indicator["confidence_index"],
        })
    objective = [item for item in components if item["metric_key"] != "energy_perceived"]
    objective_weight = sum(item["weight"] for item in objective)
    if len(objective) < 2 or objective_weight < 0.55:
        return {
            "date_ref": date_ref.isoformat(),
            "score": None,
            "classification": None,
            "label": "Dados insuficientes",
            "state": "insufficient_data",
            "confidence": "unavailable",
            "confidence_index": 0.0,
            "coverage": {
                "objective_components": len(objective),
                "objective_weight": round(objective_weight, 2),
                "status": "insufficient",
            },
            "components": components,
            "indicators": indicators,
            "factors": [],
            "limitations": [
                f"{item['label']}: {item['reason'] or item['status']}"
                for item in indicators.values()
                if item["score"] is None
            ],
            "missing_signals": [
                key for key, item in indicators.items()
                if key in {"sleep_minutes", "hrv_ms", "rhr_bpm"} and item["score"] is None
            ],
            "primary_action": "Há dados insuficientes para estimar a prontidão com confiança. Confira a cobertura dos indicadores.",
            "method_version": SCORING_VERSION,
        }

    total_weight = sum(item["weight"] for item in components)
    score = sum(item["score"] * item["weight"] for item in components) / total_weight
    confidence_index = sum(item["confidence_index"] * item["weight"] for item in components) / total_weight
    uses_summary = any(
        indicators[item["metric_key"]]["score_evidence"] == ZEPP_SUMMARY_EVIDENCE
        for item in objective
    )
    partial = len(objective) < 3 or uses_summary
    if uses_summary:
        confidence_index = min(confidence_index, ZEPP_SUMMARY_CONFIDENCE_CAP)
    elif partial or any(item["confidence_index"] < 60 for item in objective):
        confidence_index = min(confidence_index, 79.0)
    classification = classify_score(score)
    factors = []
    for item in components:
        metric_key = item["metric_key"]
        indicator = indicators[metric_key]
        delta = indicator.get("delta_pct")
        if delta is None and metric_key == "sleep_minutes" and sleep_target_hours:
            delta = (indicator["value"] / (sleep_target_hours * 60) - 1) * 100
        if delta is None:
            continue
        impact = "negative" if item["score"] < 75 else "positive" if item["score"] >= 90 else "neutral"
        if impact != "neutral":
            factors.append({
                "metric": metric_key,
                "label": indicator["label"],
                "change_pct": round(delta, 1),
                "impact": impact,
                "contribution": round((item["score"] - 90) * item["weight"], 1),
            })
    factors.sort(key=lambda item: abs(item["contribution"]), reverse=True)

    if score < 60:
        action = "Considere priorizar o descanso e observe como se sente antes de decidir a intensidade das atividades."
        state = "recover"
    elif score < 75:
        action = "Observe sua disposição e mantenha a rotina em uma intensidade confortável."
        state = "moderate"
    else:
        action = "Os sinais disponíveis estão próximos ou acima das suas referências. Ajuste as atividades à sua disposição."
        state = "optimal"

    limitations = [
        f"{item['label']}: {item['reason'] or item['status']}"
        for item in indicators.values()
        if item["score"] is None
    ]
    if uses_summary:
        state = "moderate" if state == "optimal" else state
        action = "Considere sua disposição ao decidir a intensidade das atividades. A estimativa tem confiança baixa."
        limitations.insert(0, "Estimativa parcial baseada em resumos da Zepp com cobertura de medição desconhecida.")

    return {
        "date_ref": date_ref.isoformat(),
        "score": int(math.floor(score + 0.5)),
        "classification": classification,
        "label": classification,
        "state": state,
        "confidence": _confidence_label(confidence_index),
        "confidence_index": round(confidence_index, 1),
        "coverage": {
            "objective_components": len(objective),
            "objective_weight": round(objective_weight, 2),
            "status": "partial" if partial else "complete",
        },
        "components": components,
        "indicators": indicators,
        "factors": factors[:4],
        "limitations": limitations,
        "missing_signals": [
            key for key, item in indicators.items()
            if key in {"sleep_minutes", "hrv_ms", "rhr_bpm"} and item["score"] is None
        ],
        "primary_action": action,
        "method_version": SCORING_VERSION,
    }
