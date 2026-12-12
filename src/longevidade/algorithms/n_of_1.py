"""Descriptive comparisons and guarded exploratory statistics for two periods."""

from __future__ import annotations

import math
from statistics import mean
from typing import Sequence

import numpy as np
from scipy import stats


INFERENCE_METHOD = "welch_cohen_exploratory@2"
INFERENCE_LIMITATION = (
    "A comparação entre períodos não ajusta a dependência entre dias nem outros fatores "
    "e não permite atribuir a mudança à intervenção."
)
UNAVAILABLE_MESSAGES = {
    "insufficient_observations": "São necessárias pelo menos 3 observações em cada período.",
    "zero_variance": "Pelo menos um período tem valores constantes.",
    "incompatible_observations": "Há observações com qualidade insuficiente ou diferenças conhecidas de fonte, método ou dispositivo.",
    "temporal_trend": "Pelo menos um período apresenta tendência contínua ao longo dos dias observados.",
    "invalid_periods": "Os períodos registrados são inválidos ou se sobrepõem.",
    "numerical_failure": "Os valores disponíveis não permitiram calcular uma estimativa estável.",
}


def is_observation(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _monotonic_trend(values: list[float]) -> bool:
    if len(set(values)) < 3:
        return False
    return all(a <= b for a, b in zip(values, values[1:])) or all(a >= b for a, b in zip(values, values[1:]))


def analyze_n_of_1(
    control_values: Sequence[float | None],
    treatment_values: Sequence[float | None],
    *,
    blocked_reason: str | None = None,
) -> dict:
    """Summarize ordered observations, then evaluate eligibility for Welch and Cohen."""
    control = [float(value) for value in control_values if value is not None and is_observation(value)]
    treatment = [float(value) for value in treatment_values if value is not None and is_observation(value)]
    control_mean = mean(control) if control else None
    treatment_mean = mean(treatment) if treatment else None
    diff = None if control_mean is None or treatment_mean is None else treatment_mean - control_mean
    diff_pct = diff / control_mean * 100 if diff is not None and control_mean else None
    result = {
        "control_mean": control_mean,
        "treatment_mean": treatment_mean,
        "diff_mean": diff if is_observation(diff) else None,
        "diff_pct": diff_pct if is_observation(diff_pct) else None,
        "cohens_d": None,
        "p_value": None,
        "statistically_significant": None,
        "effect_interpretation": None,
    }

    reason = blocked_reason
    if reason is None:
        if any(value is not None and not is_observation(value) for value in (*control_values, *treatment_values)):
            reason = "incompatible_observations"
        elif min(len(control), len(treatment)) < 3:
            reason = "insufficient_observations"
        elif len(set(control)) == 1 or len(set(treatment)) == 1:
            reason = "zero_variance"
        elif _monotonic_trend(control) or _monotonic_trend(treatment):
            reason = "temporal_trend"
        elif result["diff_mean"] is None:
            reason = "numerical_failure"

    if reason is None:
        with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
            c_var, t_var = np.var(control, ddof=1), np.var(treatment, ddof=1)
            degrees = len(control) + len(treatment) - 2
            pooled_var = c_var * ((len(control) - 1) / degrees) + t_var * ((len(treatment) - 1) / degrees)
        if not math.isfinite(pooled_var) or min(c_var, t_var, pooled_var) <= 0:
            reason = "numerical_failure"
        else:
            with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
                effect = float(diff / math.sqrt(pooled_var))
                test = stats.ttest_ind_from_stats(
                    treatment_mean, math.sqrt(t_var), len(treatment),
                    control_mean, math.sqrt(c_var), len(control),
                    equal_var=False,
                )
                p_value = float(test.pvalue)
            if not math.isfinite(effect) or not math.isfinite(test.statistic) or not 0 <= p_value <= 1:
                reason = "numerical_failure"
            else:
                magnitude = abs(effect)
                result.update(
                    cohens_d=effect,
                    p_value=p_value,
                    statistically_significant=p_value < 0.05,
                    effect_interpretation=next(
                        label for bound, label in (
                            (0.2, "Desprezível"), (0.5, "Pequeno"), (0.8, "Médio"), (math.inf, "Grande"),
                        ) if magnitude < bound
                    ),
                )

    result["inference"] = {
        "status": "unavailable" if reason else "exploratory",
        "reason": reason,
        "message": UNAVAILABLE_MESSAGES[reason] if reason else None,
        "method": None if reason else INFERENCE_METHOD,
        "limitation": INFERENCE_LIMITATION,
    }
    return result
