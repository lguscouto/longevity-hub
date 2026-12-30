"""
Motor de Associações Pessoais & Shrinkage Bayesiano (Fase 3 / Aprimorado).
Aprende relações individuais empíricas (n de exposições, contraste vs. dias não expostos,
Cohen's d, correlações, lags e feedback) integrando eventos manuais e fatores reais
extraídos automaticamente de wearables e treinos.
"""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

from longevidade.context.models import PersonalAssociation
from longevidade.db.workout_policy import EVENT_FILTER


FACTOR_DISPLAY_NAMES: Dict[str, str] = {
    "alcohol": "Consumo de Álcool",
    "sleep_deficit": "Déficit de Sono",
    "late_bedtime": "Dormir Tarde (Madrugada)",
    "acute_training_load": "Carga de Treino Elevada",
    "late_workout": "Treino Noturno (após 18h)",
    "symptom": "Sintomas ou Doença",
    "late_caffeine": "Cafeína Tardia",
    "travel": "Viagem ou Fuso",
    "stress": "Estresse Diário Elevado",
    "heavy_meal": "Refeição Pesada Tardia",
    "high_activity_steps": "Dia Muito Ativo (≥10 mil passos)",
}

METRIC_DISPLAY_MAP: Dict[str, Tuple[str, str]] = {
    "hrv_ms": ("HRV (VFC)", "ms"),
    "rhr_bpm": ("FC de Repouso", "bpm"),
    "sleep_minutes": ("Duração do Sono", "min"),
    "sleep_deep_min": ("Sono Profundo", "min"),
    "sleep_rem_min": ("Sono REM", "min"),
    "body_battery_start": ("Bateria Corporal", "pts"),
    "weight_kg": ("Peso Corporal", "kg"),
}

CANDIDATE_FACTORS_FOR_METRIC: Dict[str, List[Tuple[str, int]]] = {
    "hrv_ms": [
        ("alcohol", 24),
        ("alcohol", 36),
        ("sleep_deficit", 24),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("acute_training_load", 48),
        ("late_workout", 24),
        ("symptom", 48),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "rhr_bpm": [
        ("alcohol", 24),
        ("alcohol", 36),
        ("sleep_deficit", 24),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("late_workout", 24),
        ("symptom", 48),
        ("late_caffeine", 12),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "sleep_minutes": [
        ("alcohol", 24),
        ("late_caffeine", 12),
        ("late_caffeine", 24),
        ("heavy_meal", 12),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("late_workout", 24),
        ("travel", 48),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "sleep_deep_min": [
        ("alcohol", 24),
        ("late_caffeine", 12),
        ("late_caffeine", 24),
        ("heavy_meal", 12),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("late_workout", 24),
        ("travel", 48),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "sleep_rem_min": [
        ("alcohol", 24),
        ("late_caffeine", 12),
        ("late_caffeine", 24),
        ("heavy_meal", 12),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("late_workout", 24),
        ("travel", 48),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "body_battery_start": [
        ("alcohol", 24),
        ("sleep_deficit", 24),
        ("late_bedtime", 24),
        ("acute_training_load", 24),
        ("late_workout", 24),
        ("symptom", 48),
        ("stress", 24),
        ("high_activity_steps", 24),
    ],
    "weight_kg": [
        ("heavy_meal", 24),
        ("travel", 72),
        ("acute_training_load", 48),
    ],
}

_MIN_VALID_SLEEP_MINUTES = 120.0

_NEUTRAL_THRESHOLDS: Dict[str, Tuple[float, float]] = {
    "hrv_ms": (2.0, 1.0),
    "rhr_bpm": (2.0, 1.2),
    "sleep_minutes": (2.5, 12.0),
    "sleep_deep_min": (3.0, 4.0),
    "sleep_rem_min": (3.0, 5.0),
    "body_battery_start": (3.0, 2.0),
    "weight_kg": (1.0, 0.8),
}


def _median(values: List[float]) -> float:
    """Calcula a mediana de uma lista não vazia de floats."""
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 != 0:
        return float(ordered[mid])
    return float((ordered[mid - 1] + ordered[mid]) / 2.0)


def _pearson_correlation(x: List[float], y: List[float]) -> Optional[float]:
    """Calcula coeficiente de correlação de Pearson entre x e y."""
    n = len(x)
    if n < 3:
        return None
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    var_x = sum((xi - mean_x) ** 2 for xi in x)
    var_y = sum((yi - mean_y) ** 2 for yi in y)
    if var_x <= 1e-9 or var_y <= 1e-9:
        return None  # Sem variação suficiente
    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    r = cov / math.sqrt(var_x * var_y)
    return round(max(-1.0, min(1.0, r)), 3)


def _compute_cohens_d(exposed_vals: List[float], unexposed_vals: List[float]) -> Optional[float]:
    """Calcula Cohen's d entre grupo exposto e não exposto."""
    n_e = len(exposed_vals)
    n_u = len(unexposed_vals)
    if n_e < 2 or n_u < 2:
        return None
    mean_e = sum(exposed_vals) / n_e
    mean_u = sum(unexposed_vals) / n_u
    var_e = sum((v - mean_e) ** 2 for v in exposed_vals) / (n_e - 1)
    var_u = sum((v - mean_u) ** 2 for v in unexposed_vals) / (n_u - 1)

    pooled_var = ((n_e - 1) * var_e + (n_u - 1) * var_u) / max(1, n_e + n_u - 2)
    if pooled_var <= 1e-9:
        return 0.0
    d = (mean_e - mean_u) / math.sqrt(pooled_var)
    return round(d, 3)


def _parse_event_datetime(
    ts_str: Optional[str],
    date_ref: str,
    time_ref: Optional[str],
    default_time: str = "18:00",
) -> datetime:
    """Resolve data/hora local prioritariamente via date_ref + time_ref, com fallback para ISO timestamp."""
    if date_ref and time_ref and len(time_ref.strip()) >= 5:
        hhmm = time_ref.strip()[:5]
        try:
            return datetime.strptime(f"{date_ref} {hhmm}:00", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass

    if ts_str:
        try:
            cleaned = ts_str.replace("Z", "+00:00")
            return datetime.fromisoformat(cleaned).replace(tzinfo=None)
        except Exception:
            pass

    return datetime.strptime(f"{date_ref} {default_time}:00", "%Y-%m-%d %H:%M:%S")


def _is_light_walk(meta: Dict[str, Any]) -> bool:
    """Identifica caminhadas leves que não representam carga aguda ou treino noturno intenso."""
    category = str(meta.get("category") or "").strip().lower()
    if category != "caminhada":
        return False
    dur = float(meta.get("duration_min") or 0.0)
    cal = float(meta.get("calories") or 0.0)
    return dur < 45.0 and cal < 300.0


def _format_metric_value(target_metric: str, value: float) -> str:
    """Formata um valor numérico na unidade legível da métrica."""
    if target_metric == "sleep_minutes":
        total_min = max(0, int(round(value)))
        return f"{total_min // 60}h {total_min % 60:02d}m"
    if target_metric in ("sleep_deep_min", "sleep_rem_min"):
        total_min = max(0, int(round(value)))
        if total_min >= 60:
            return f"{total_min // 60}h {total_min % 60:02d}m"
        return f"{total_min} min"
    _, unit = METRIC_DISPLAY_MAP.get(target_metric, (target_metric, ""))
    return f"{value:.1f} {unit}".strip()


def _format_delta_abs(target_metric: str, delta_abs: float) -> str:
    """Formata a diferença absoluta com sinal e unidade legível."""
    sign = "+" if delta_abs > 0 else ("-" if delta_abs < 0 else "")
    if target_metric in ("sleep_minutes", "sleep_deep_min", "sleep_rem_min"):
        mins = abs(int(round(delta_abs)))
        if mins >= 60:
            return f"{sign}{mins // 60}h {mins % 60:02d}m"
        return f"{sign}{mins} min"
    _, unit = METRIC_DISPLAY_MAP.get(target_metric, (target_metric, ""))
    if abs(delta_abs) < 0.05:
        return f"0.0 {unit}".strip()
    return f"{delta_abs:+.1f} {unit}".strip()


def _classify_impact(
    target_metric: str,
    mean_delta_pct: float,
    mean_delta_abs: float,
) -> Tuple[str, str]:
    """Classifica o impacto fisiológico em 'negative', 'positive' ou 'neutral'."""
    pct_thr, abs_thr = _NEUTRAL_THRESHOLDS.get(target_metric, (2.0, 1.0))

    if abs(mean_delta_pct) < pct_thr and abs(mean_delta_abs) < abs_thr:
        return "neutral", "Boa Adaptação / Estável"

    if target_metric in (
        "hrv_ms",
        "sleep_minutes",
        "sleep_deep_min",
        "sleep_rem_min",
        "body_battery_start",
    ):
        if mean_delta_pct < 0:
            return "negative", "Exige Atenção / Desgaste"
        return "positive", "Impacto Favorável"

    if target_metric == "rhr_bpm":
        if mean_delta_pct > 0:
            return "negative", "Exige Atenção / Desgaste"
        return "positive", "Impacto Favorável"

    return "neutral", "Alteração Observada"


def _build_practical_takeaway(
    target_metric: str,
    metric_label: str,
    factor_name: str,
    impact_type: str,
    exposed_mean: float,
    unexposed_mean: float,
    mean_delta_abs: float,
) -> str:
    """Gera uma frase curta e acionável em linguagem clara com valores concretos."""
    exp_str = _format_metric_value(target_metric, exposed_mean)
    unexp_str = _format_metric_value(target_metric, unexposed_mean)
    delta_str = _format_delta_abs(target_metric, mean_delta_abs)
    delta_mag_str = delta_str.lstrip("+-")
    factor_lower = factor_name.lower()

    metric_phrase_map = {
        "hrv_ms": "Seu HRV",
        "rhr_bpm": "Sua FC de repouso",
        "sleep_minutes": "Sua duração do sono",
        "sleep_deep_min": "Seu sono profundo",
        "sleep_rem_min": "Seu sono REM",
        "body_battery_start": "Sua bateria corporal",
        "weight_kg": "Seu peso corporal",
    }
    metric_subject = metric_phrase_map.get(target_metric, f"Seu indicador ({metric_label})")

    if impact_type == "neutral":
        return (
            f"{metric_subject} permanece estável ({exp_str} vs. {unexp_str} habitual), "
            f"indicando boa adaptação ao padrão \"{factor_lower}\"."
        )
    if impact_type == "negative":
        if target_metric in ("sleep_minutes", "sleep_deep_min", "sleep_rem_min"):
            sleep_noun_map = {
                "sleep_minutes": "seu sono",
                "sleep_deep_min": "seu sono profundo",
                "sleep_rem_min": "seu sono REM",
            }
            sleep_noun = sleep_noun_map[target_metric]
            return (
                f"Quando ocorre \"{factor_lower}\", {sleep_noun} cai em média {delta_mag_str} "
                f"({exp_str} vs. {unexp_str} habitual)."
            )
        if target_metric == "body_battery_start":
            return (
                f"Após \"{factor_lower}\", sua bateria corporal inicia {delta_mag_str} mais baixa "
                f"({exp_str} vs. {unexp_str} habitual)."
            )
        if target_metric == "hrv_ms":
            return (
                f"Após \"{factor_lower}\", seu HRV cai {delta_mag_str} ({exp_str} vs. {unexp_str} habitual), "
                "sinalizando maior demanda de recuperação."
            )
        if target_metric == "rhr_bpm":
            return (
                f"Após \"{factor_lower}\", sua FC de repouso sobe {delta_mag_str} ({exp_str} vs. {unexp_str} habitual), "
                "indicando esforço fisiológico extra."
            )
        return (
            f"Quando ocorre \"{factor_lower}\", há variação de {delta_str} ({exp_str} vs. {unexp_str} habitual)."
        )

    if target_metric == "rhr_bpm":
        return (
            f"Quando ocorre \"{factor_lower}\", sua FC de repouso reduz em média {delta_mag_str} "
            f"({exp_str} vs. {unexp_str} habitual)."
        )
    positive_subject_map = {
        "hrv_ms": "seu HRV",
        "rhr_bpm": "sua FC de repouso",
        "sleep_minutes": "sua duração do sono",
        "sleep_deep_min": "seu sono profundo",
        "sleep_rem_min": "seu sono REM",
        "body_battery_start": "sua bateria corporal",
        "weight_kg": "seu peso corporal",
    }
    pos_subject = positive_subject_map.get(target_metric, metric_subject.lower())
    return (
        f"Quando ocorre \"{factor_lower}\", {pos_subject} sobe em média {delta_mag_str} "
        f"({exp_str} vs. {unexp_str} habitual)."
    )


def get_user_feedback_counts(
    conn: sqlite3.Connection, target_metric: str, factor_key: str
) -> Tuple[int, int]:
    """Retorna contagem de feedback positivo (relevante/útil) e negativo (não relevante)."""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT is_helpful, user_rating
        FROM insight_feedback
        WHERE target_metric = ? AND (factor_key = ? OR factor_key IS NULL);
        """,
        (target_metric, factor_key),
    )
    rows = cur.fetchall()
    pos = sum(1 for r in rows if r[0] == 1 or r[1] == "relevant")
    neg = sum(1 for r in rows if r[0] == 0 or r[1] == "irrelevant")
    return pos, neg


def _extract_sleep_deficit_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Identifica noites válidas com déficit >= 45 min em relação à média dos últimos 30 dias."""
    cur = conn.execute(
        """
        SELECT date_ref, sleep_minutes
        FROM daily_metrics
        WHERE sleep_minutes IS NOT NULL AND sleep_minutes >= ?
        ORDER BY date_ref ASC;
        """,
        (_MIN_VALID_SLEEP_MINUTES,),
    )
    sleep_data = {r[0]: float(r[1]) for r in cur.fetchall()}
    sleep_dates = sorted(sleep_data.keys())

    events: List[Tuple[datetime, float, str]] = []
    for i, d in enumerate(sleep_dates):
        prev_dates = sleep_dates[max(0, i - 30) : i]
        if len(prev_dates) >= 7:
            avg_sleep = sum(sleep_data[pd] for pd in prev_dates) / len(prev_dates)
            cur_val = sleep_data[d]
            if avg_sleep - cur_val >= 45.0:
                dt = datetime.strptime(f"{d} 06:00:00", "%Y-%m-%d %H:%M:%S")
                events.append((dt, round(avg_sleep - cur_val, 1), d))
    return events


def _extract_late_bedtime_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Extrai noites em que o início do sono (sleep_start) ocorreu após 00:30 na madrugada."""
    cur = conn.execute(
        """
        SELECT date_ref, sleep_start
        FROM daily_metrics
        WHERE sleep_start IS NOT NULL
          AND (sleep_minutes IS NULL OR sleep_minutes >= ?)
        ORDER BY date_ref ASC;
        """,
        (_MIN_VALID_SLEEP_MINUTES,),
    )
    events: List[Tuple[datetime, float, str]] = []
    for d_ref, sleep_start in cur.fetchall():
        if not sleep_start or "T" not in str(sleep_start):
            continue
        try:
            dt_start = datetime.fromisoformat(str(sleep_start).replace("Z", "+00:00"))
        except ValueError:
            continue
        hr, mn = dt_start.hour, dt_start.minute
        if (hr == 0 and mn >= 30) or (1 <= hr <= 5):
            ev_dt = datetime.strptime(f"{d_ref} 01:30:00", "%Y-%m-%d %H:%M:%S")
            dose = float(hr * 60 + mn)
            events.append((ev_dt, dose, d_ref))
    return events


def _extract_acute_training_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Extrai sessões de carga elevada, filtrando caminhadas leves e somando training_load_daily."""
    cur = conn.execute(
        f"""
        SELECT timestamp, date_ref, time_ref, metadata_json
        FROM health_events
        WHERE event_type = 'workout' AND {EVENT_FILTER}
        ORDER BY date_ref ASC;
        """
    )
    events: List[Tuple[datetime, float, str]] = []
    covered_dates: Set[str] = set()

    for ts_str, d_ref, t_ref, meta_raw in cur.fetchall():
        meta = json.loads(meta_raw) if meta_raw else {}
        if _is_light_walk(meta):
            continue

        vol = float(meta.get("volume_kg", 0) or 0)
        dur = float(meta.get("duration_min", 0) or 0)
        cal = float(meta.get("calories", 0) or 0)
        has_numeric_meta = (vol > 0) or (dur > 0) or (cal > 0)

        if has_numeric_meta and not (vol >= 2500.0 or dur >= 50.0 or cal >= 400.0):
            continue

        dose = vol if vol > 0 else (dur if dur > 0 else (cal if cal > 0 else 1.0))
        dt = _parse_event_datetime(ts_str, d_ref, t_ref, default_time="18:00")
        events.append((dt, dose, d_ref))
        covered_dates.add(d_ref)

    tl_cur = conn.execute(
        """
        SELECT date_ref, training_load_daily
        FROM daily_metrics
        WHERE training_load_daily IS NOT NULL AND training_load_daily >= 45.0
        ORDER BY date_ref ASC;
        """
    )
    for d_ref, tl_val in tl_cur.fetchall():
        if d_ref not in covered_dates:
            dt = datetime.strptime(f"{d_ref} 18:00:00", "%Y-%m-%d %H:%M:%S")
            events.append((dt, float(tl_val), d_ref))
            covered_dates.add(d_ref)

    return events


def _extract_late_workout_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Extrai treinos realizados a partir das 18h, ignorando caminhadas leves."""
    cur = conn.execute(
        f"""
        SELECT timestamp, date_ref, time_ref, metadata_json
        FROM health_events
        WHERE event_type = 'workout' AND {EVENT_FILTER}
        ORDER BY date_ref ASC;
        """
    )
    events: List[Tuple[datetime, float, str]] = []
    for ts_str, d_ref, t_ref, meta_raw in cur.fetchall():
        meta = json.loads(meta_raw) if meta_raw else {}
        if _is_light_walk(meta):
            continue
        dt = _parse_event_datetime(ts_str, d_ref, t_ref, default_time="12:00")
        if dt.hour < 18:
            continue
        vol = float(meta.get("volume_kg", 0) or 0)
        dur = float(meta.get("duration_min", 0) or 0)
        dose = vol if vol > 0 else (dur or 1.0)
        events.append((dt, dose, d_ref))
    return events


def _extract_stress_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Combina eventos manuais de estresse com dias de avgStress >= 40 do wearable."""
    cur = conn.execute(
        """
        SELECT timestamp, date_ref, time_ref, metadata_json
        FROM health_events
        WHERE event_type = 'stress'
        ORDER BY date_ref ASC;
        """
    )
    events: List[Tuple[datetime, float, str]] = []
    covered_dates: Set[str] = set()

    for ts_str, d_ref, t_ref, meta_raw in cur.fetchall():
        meta = json.loads(meta_raw) if meta_raw else {}
        dose = float(meta.get("dose", meta.get("avg_stress", 50.0)) or 50.0)
        dt = _parse_event_datetime(ts_str, d_ref, t_ref, default_time="20:00")
        events.append((dt, dose, d_ref))
        covered_dates.add(d_ref)

    dm_cur = conn.execute(
        """
        SELECT date_ref, all_day_stress_summary_json
        FROM daily_metrics
        WHERE all_day_stress_summary_json IS NOT NULL
        ORDER BY date_ref ASC;
        """
    )
    for d_ref, raw_json in dm_cur.fetchall():
        if d_ref in covered_dates:
            continue
        try:
            summary = json.loads(raw_json)
        except Exception:
            continue
        avg_stress = summary.get("avgStress")
        if avg_stress is not None and float(avg_stress) >= 40.0:
            dt = datetime.strptime(f"{d_ref} 20:00:00", "%Y-%m-%d %H:%M:%S")
            events.append((dt, float(avg_stress), d_ref))
            covered_dates.add(d_ref)

    return events


def _extract_high_steps_events(conn: sqlite3.Connection) -> List[Tuple[datetime, float, str]]:
    """Extrai dias altamente ativos com 10.000 ou mais passos registrados."""
    cur = conn.execute(
        """
        SELECT date_ref, steps
        FROM daily_metrics
        WHERE steps IS NOT NULL AND steps >= 10000
        ORDER BY date_ref ASC;
        """
    )
    events: List[Tuple[datetime, float, str]] = []
    for d_ref, steps_val in cur.fetchall():
        dt = datetime.strptime(f"{d_ref} 20:00:00", "%Y-%m-%d %H:%M:%S")
        events.append((dt, float(steps_val), d_ref))
    return events


def _extract_generic_health_events(
    conn: sqlite3.Connection, factor_key: str
) -> List[Tuple[datetime, float, str]]:
    """Extrai eventos manuais de health_events para fatores genéricos."""
    cur = conn.execute(
        """
        SELECT timestamp, date_ref, time_ref, metadata_json
        FROM health_events
        WHERE event_type = ?
        ORDER BY date_ref ASC;
        """,
        (factor_key,),
    )
    events: List[Tuple[datetime, float, str]] = []
    for ts_str, d_ref, t_ref, meta_raw in cur.fetchall():
        meta = json.loads(meta_raw) if meta_raw else {}
        dose = float(meta.get("servings", meta.get("dose", meta.get("cups", 1.0))) or 1.0)
        dt = _parse_event_datetime(ts_str, d_ref, t_ref, default_time="21:00")
        events.append((dt, dose, d_ref))
    return events


def _extract_factor_events(
    conn: sqlite3.Connection, factor_key: str
) -> List[Tuple[datetime, float, str]]:
    """Despacha a extração de ocorrências com timestamp local para o fator solicitado."""
    if factor_key == "sleep_deficit":
        return _extract_sleep_deficit_events(conn)
    if factor_key == "late_bedtime":
        return _extract_late_bedtime_events(conn)
    if factor_key == "acute_training_load":
        return _extract_acute_training_events(conn)
    if factor_key == "late_workout":
        return _extract_late_workout_events(conn)
    if factor_key == "stress":
        return _extract_stress_events(conn)
    if factor_key == "high_activity_steps":
        return _extract_high_steps_events(conn)
    return _extract_generic_health_events(conn, factor_key)


def extract_paired_factor_data(
    conn: sqlite3.Connection,
    target_metric: str,
    factor_key: str,
    window_hours: int = 24,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Identifica pares de observação no histórico:
    - exposed_days: dias em que o fator ocorreu na janela temporal prévia com a métrica medida.
    - unexposed_days: dias em que o fator NÃO ocorreu na janela prévia e a métrica foi medida.
    """
    col_map = {
        "hrv_ms": "hrv_ms",
        "rhr_bpm": "rhr_bpm",
        "sleep_minutes": "sleep_minutes",
        "sleep_deep_min": "sleep_deep_min",
        "sleep_rem_min": "sleep_rem_min",
        "body_battery_start": "body_battery_start",
        "weight_kg": "weight_kg",
    }
    col = col_map.get(target_metric)
    if not col:
        return [], []

    if target_metric == "sleep_minutes":
        cur = conn.execute(
            """
            SELECT date_ref, sleep_minutes
            FROM daily_metrics
            WHERE sleep_minutes IS NOT NULL AND sleep_minutes >= ?
            ORDER BY date_ref ASC;
            """,
            (_MIN_VALID_SLEEP_MINUTES,),
        )
    elif target_metric in ("sleep_deep_min", "sleep_rem_min"):
        cur = conn.execute(
            f"""
            SELECT date_ref, {col}
            FROM daily_metrics
            WHERE {col} IS NOT NULL AND {col} > 0
              AND (sleep_minutes IS NULL OR sleep_minutes >= ?)
            ORDER BY date_ref ASC;
            """,
            (_MIN_VALID_SLEEP_MINUTES,),
        )
    else:
        cur = conn.execute(
            f"""
            SELECT date_ref, {col}
            FROM daily_metrics
            WHERE {col} IS NOT NULL AND {col} >= 1e-9
            ORDER BY date_ref ASC;
            """,
        )
    metric_rows = cur.fetchall()
    if len(metric_rows) < 5:
        return [], []

    date_to_val: Dict[str, float] = {r[0]: float(r[1]) for r in metric_rows}
    all_dates = sorted(date_to_val.keys())

    factor_events_with_time = _extract_factor_events(conn, factor_key)

    exposed_list: List[Dict[str, Any]] = []
    unexposed_list: List[Dict[str, Any]] = []

    for i, target_d in enumerate(all_dates):
        prior_dates = all_dates[max(0, i - 30) : i]
        if len(prior_dates) < 7:
            continue

        baseline_median = _median([date_to_val[pd] for pd in prior_dates])
        if baseline_median <= 0:
            continue

        obs_val = date_to_val[target_d]
        delta_abs = obs_val - baseline_median
        delta_pct = (delta_abs / baseline_median) * 100.0

        ref_metric_dt = datetime.strptime(f"{target_d} 08:00:00", "%Y-%m-%d %H:%M:%S")
        matched_events = [
            (ev_dt, dose)
            for ev_dt, dose, _ in factor_events_with_time
            if 0.0 <= (ref_metric_dt - ev_dt).total_seconds() / 3600.0 <= float(window_hours)
        ]

        item: Dict[str, Any] = {
            "date_ref": target_d,
            "observed_value": obs_val,
            "baseline_value": round(baseline_median, 2),
            "delta_abs": round(delta_abs, 2),
            "delta_pct": round(delta_pct, 2),
        }

        if matched_events:
            item["dose"] = max(d for _, d in matched_events)
            exposed_list.append(item)
        else:
            unexposed_list.append(item)

    return exposed_list, unexposed_list


def compute_personal_association(
    conn: sqlite3.Connection,
    target_metric: str,
    factor_key: str,
    window_hours: int = 24,
) -> Optional[PersonalAssociation]:
    """Calcula estatísticas de associação individual, contraste líquido e shrinkage bayesiano."""
    exposed, unexposed = extract_paired_factor_data(
        conn, target_metric, factor_key, window_hours
    )
    n = len(exposed)
    if n == 0:
        return None

    factor_name = FACTOR_DISPLAY_NAMES.get(factor_key, factor_key)
    metric_label, unit = METRIC_DISPLAY_MAP.get(target_metric, (target_metric, ""))

    exposed_deltas = [item["delta_pct"] for item in exposed]
    exposed_deltas_abs = [item["delta_abs"] for item in exposed]
    exposed_vals = [item["observed_value"] for item in exposed]
    unexposed_vals = [item["observed_value"] for item in unexposed]

    if len(unexposed) >= 5:
        mean_unexp_pct = sum(item["delta_pct"] for item in unexposed) / len(unexposed)
        mean_unexp_abs = sum(item["delta_abs"] for item in unexposed) / len(unexposed)
        net_delta_pct = (sum(exposed_deltas) / n) - mean_unexp_pct
        net_delta_abs = (sum(exposed_deltas_abs) / n) - mean_unexp_abs
    else:
        net_delta_pct = sum(exposed_deltas) / n
        net_delta_abs = sum(exposed_deltas_abs) / n

    raw_unexposed_mean = _median([item["baseline_value"] for item in exposed])
    unexposed_mean = round(raw_unexposed_mean, 1)
    mean_delta_abs = round(net_delta_abs, 1)
    exposed_mean = round(unexposed_mean + mean_delta_abs, 1)
    if target_metric == "body_battery_start" and raw_unexposed_mean > 0:
        net_delta_pct = (net_delta_abs / raw_unexposed_mean) * 100.0
    mean_delta_pct = round(net_delta_pct, 2)

    cohens_d = _compute_cohens_d(exposed_vals, unexposed_vals)

    doses = [item.get("dose", 1.0) for item in exposed]
    correlation = _pearson_correlation(doses, exposed_deltas)

    if n >= 14:
        confidence = "high"
    elif n >= 5:
        confidence = "moderate"
    else:
        confidence = "low"

    pos_fb, neg_fb = get_user_feedback_counts(conn, target_metric, factor_key)
    feedback_balance = pos_fb - neg_fb

    n_max = 15.0
    base_shrinkage = min(n, int(n_max)) / n_max
    feedback_mult = max(0.2, min(1.5, 1.0 + 0.15 * feedback_balance))
    calibrated_shrinkage = round(min(1.0, max(0.0, base_shrinkage * feedback_mult)), 3)

    impact_type, impact_label = _classify_impact(target_metric, mean_delta_pct, mean_delta_abs)
    practical_takeaway = _build_practical_takeaway(
        target_metric=target_metric,
        metric_label=metric_label,
        factor_name=factor_name,
        impact_type=impact_type,
        exposed_mean=exposed_mean,
        unexposed_mean=unexposed_mean,
        mean_delta_abs=mean_delta_abs,
    )

    direction = "redução" if mean_delta_pct < 0 else "elevação"
    delta_mag = abs(round(mean_delta_pct, 1))
    delta_abs_str = _format_delta_abs(target_metric, mean_delta_abs)

    headline = f"{factor_name} associado a {direction} de {delta_mag}% no {metric_label}"
    evidence_text = (
        f"No seu histórico pessoal (n={n}), episódios de {factor_name.lower()} "
        f"foram acompanhados por {direction} líquida de {delta_mag}% ({delta_abs_str}) "
        f"no {metric_label} (janela de {window_hours}h)."
    )
    if feedback_balance > 0:
        evidence_text += " Calibrado positivamente com base nas suas avaliações."
    elif feedback_balance < 0:
        evidence_text += " Atenuado com base no seu feedback prévio."

    first_obs = exposed[0]["date_ref"] if exposed else None
    last_obs = exposed[-1]["date_ref"] if exposed else None

    total_metric_days = len(exposed) + len(unexposed)
    data_coverage = (
        round((n / total_metric_days) * 100.0, 1) if total_metric_days > 0 else 0.0
    )

    metadata_payload = {
        "positive_feedback_count": pos_fb,
        "negative_feedback_count": neg_fb,
        "feedback_multiplier": round(feedback_mult, 2),
        "mean_delta_pct": mean_delta_pct,
        "mean_delta_abs": mean_delta_abs,
        "exposed_mean": exposed_mean,
        "unexposed_mean": unexposed_mean,
        "unexposed_sample_size": len(unexposed),
        "target_metric_name": metric_label,
        "unit": unit,
        "impact_type": impact_type,
        "impact_label": impact_label,
        "practical_takeaway": practical_takeaway,
        "cohens_d": cohens_d,
        "raw_samples": n,
        "unexposed_samples": len(unexposed),
        "window_hours": window_hours,
        "calculated_at": datetime.now(timezone.utc).isoformat(),
    }

    return PersonalAssociation(
        id=str(uuid4()),
        target_metric=target_metric,
        target_metric_name=metric_label,
        unit=unit,
        factor=factor_key,
        factor_name=factor_name,
        window_hours=window_hours,
        sample_size=n,
        unexposed_sample_size=len(unexposed),
        effect_size=cohens_d,
        mean_delta_pct=mean_delta_pct,
        mean_delta_abs=mean_delta_abs,
        exposed_mean=exposed_mean,
        unexposed_mean=unexposed_mean,
        correlation=correlation,
        shrinkage_factor=calibrated_shrinkage,
        confidence=confidence,
        impact_type=impact_type,
        impact_label=impact_label,
        data_coverage_pct=data_coverage,
        user_feedback_balance=feedback_balance,
        headline=headline,
        evidence_text=evidence_text,
        practical_takeaway=practical_takeaway,
        first_observation_at=first_obs,
        last_observation_at=last_obs,
        metadata=metadata_payload,
        created_at=datetime.now(timezone.utc).isoformat(),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )


def save_personal_association(conn: sqlite3.Connection, assoc: PersonalAssociation) -> None:
    """Insere ou atualiza associação pessoal na tabela personal_associations."""
    with conn:
        conn.execute(
            """
            INSERT INTO personal_associations (
                id, target_metric, factor, window_hours, sample_size,
                effect_size, correlation, shrinkage_factor, confidence,
                data_coverage_pct, mean_delta_pct, metadata_json,
                first_observation_at, last_observation_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT(target_metric, factor, window_hours) DO UPDATE SET
                sample_size = excluded.sample_size,
                effect_size = excluded.effect_size,
                correlation = excluded.correlation,
                shrinkage_factor = excluded.shrinkage_factor,
                confidence = excluded.confidence,
                data_coverage_pct = excluded.data_coverage_pct,
                mean_delta_pct = excluded.mean_delta_pct,
                metadata_json = excluded.metadata_json,
                first_observation_at = excluded.first_observation_at,
                last_observation_at = excluded.last_observation_at,
                updated_at = CURRENT_TIMESTAMP;
            """,
            (
                assoc.id,
                assoc.target_metric,
                assoc.factor,
                assoc.window_hours,
                assoc.sample_size,
                assoc.effect_size,
                assoc.correlation,
                assoc.shrinkage_factor,
                assoc.confidence,
                assoc.data_coverage_pct,
                assoc.mean_delta_pct,
                json.dumps(assoc.metadata),
                assoc.first_observation_at,
                assoc.last_observation_at,
            ),
        )


def _association_sort_key(assoc: PersonalAssociation) -> Tuple[int, float, float, int, int]:
    """Ordena associações por impacto não neutro, relevância estatística, menor janela e n."""
    is_neutral_group = 0 if assoc.impact_type in ("negative", "positive") else 1
    relevance = abs(assoc.mean_delta_pct or 0.0) * max(0.2, assoc.shrinkage_factor)
    eff = abs(assoc.effect_size or 0.0)
    return (
        is_neutral_group,
        -round(relevance, 4),
        -round(eff, 4),
        assoc.window_hours,
        -assoc.sample_size,
    )


def load_personal_associations(
    conn: sqlite3.Connection,
    target_metric: Optional[str] = None,
    min_confidence: Optional[str] = None,
    min_samples: int = 1,
) -> List[PersonalAssociation]:
    """Carrega associações pessoais persistidas do banco ordenadas por relevância prática."""
    query = """
        SELECT id, target_metric, factor, window_hours, sample_size,
               effect_size, correlation, shrinkage_factor, confidence,
               data_coverage_pct, mean_delta_pct, metadata_json,
               first_observation_at, last_observation_at, created_at, updated_at
        FROM personal_associations
        WHERE sample_size >= ?
    """
    params: List[Any] = [min_samples]

    if target_metric:
        query += " AND target_metric = ?"
        params.append(target_metric)

    if min_confidence:
        if min_confidence == "high":
            query += " AND confidence = 'high'"
        elif min_confidence == "moderate":
            query += " AND confidence IN ('moderate', 'high')"

    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()

    results: List[PersonalAssociation] = []
    for r in rows:
        meta = json.loads(r[11]) if r[11] else {}
        factor_key = r[2]
        metric_key = r[1]
        factor_name = FACTOR_DISPLAY_NAMES.get(factor_key, factor_key)
        default_label, default_unit = METRIC_DISPLAY_MAP.get(metric_key, (metric_key, ""))

        metric_label = meta.get("target_metric_name") or default_label
        unit = meta.get("unit") or default_unit

        mean_delta = float(r[10] if r[10] is not None else meta.get("mean_delta_pct", 0.0))
        mean_delta_abs = meta.get("mean_delta_abs")
        exposed_mean = meta.get("exposed_mean")
        unexposed_mean = meta.get("unexposed_mean")
        unexposed_sample_size = meta.get("unexposed_sample_size", meta.get("unexposed_samples"))

        impact_type = meta.get("impact_type")
        impact_label = meta.get("impact_label")
        if not impact_type or not impact_label:
            abs_for_class = (
                float(mean_delta_abs)
                if mean_delta_abs is not None
                else (999.0 if abs(mean_delta) >= 2.5 else 0.0)
            )
            impact_type, impact_label = _classify_impact(metric_key, mean_delta, abs_for_class)

        practical_takeaway = meta.get("practical_takeaway")
        if not practical_takeaway and exposed_mean is not None and unexposed_mean is not None and mean_delta_abs is not None:
            practical_takeaway = _build_practical_takeaway(
                target_metric=metric_key,
                metric_label=metric_label,
                factor_name=factor_name,
                impact_type=impact_type,
                exposed_mean=float(exposed_mean),
                unexposed_mean=float(unexposed_mean),
                mean_delta_abs=float(mean_delta_abs),
            )

        direction = "redução" if mean_delta < 0 else "elevação"
        n = r[4]
        window_h = r[3]

        headline = f"{factor_name} associado a {direction} de {abs(round(mean_delta, 1))}% no {metric_label}"
        evidence = (
            f"No seu histórico pessoal (n={n}), episódios de {factor_name.lower()} "
            f"foram acompanhados por {direction} média de {abs(round(mean_delta, 1))}% no {metric_label} "
            f"(janela de {window_h}h)."
        )

        pos_fb = meta.get("positive_feedback_count", 0)
        neg_fb = meta.get("negative_feedback_count", 0)
        fb_balance = pos_fb - neg_fb

        results.append(
            PersonalAssociation(
                id=r[0],
                target_metric=metric_key,
                target_metric_name=metric_label,
                unit=unit,
                factor=factor_key,
                factor_name=factor_name,
                window_hours=window_h,
                sample_size=n,
                unexposed_sample_size=unexposed_sample_size,
                effect_size=r[5],
                mean_delta_pct=mean_delta,
                mean_delta_abs=mean_delta_abs,
                exposed_mean=exposed_mean,
                unexposed_mean=unexposed_mean,
                correlation=r[6],
                shrinkage_factor=r[7] or 0.0,
                confidence=r[8],
                impact_type=impact_type,
                impact_label=impact_label,
                data_coverage_pct=r[9],
                user_feedback_balance=fb_balance,
                headline=headline,
                evidence_text=evidence,
                practical_takeaway=practical_takeaway,
                first_observation_at=r[12],
                last_observation_at=r[13],
                metadata=meta,
                created_at=r[14],
                updated_at=r[15],
            )
        )

    results.sort(key=_association_sort_key)
    return results


def recompute_all_personal_associations(
    conn: sqlite3.Connection,
    target_metric: Optional[str] = None,
) -> List[PersonalAssociation]:
    """Executa o pipeline completo de aprendizado de associações individuais, limpa obsoletas e salva."""
    metrics_to_run = (
        [target_metric]
        if target_metric
        else [
            "hrv_ms",
            "rhr_bpm",
            "sleep_minutes",
            "sleep_deep_min",
            "sleep_rem_min",
            "body_battery_start",
            "weight_kg",
        ]
    )
    computed: List[PersonalAssociation] = []

    for m in metrics_to_run:
        candidates = CANDIDATE_FACTORS_FOR_METRIC.get(m, [])
        metric_computed: List[PersonalAssociation] = []
        for factor_key, window_h in candidates:
            assoc = compute_personal_association(conn, m, factor_key, window_h)
            if assoc and assoc.sample_size >= 1:
                metric_computed.append(assoc)

        valid_pairs = {(a.factor, a.window_hours) for a in metric_computed}
        with conn:
            existing_rows = conn.execute(
                "SELECT id, factor, window_hours FROM personal_associations WHERE target_metric = ?;",
                (m,),
            ).fetchall()
            obsolete_ids = [r[0] for r in existing_rows if (r[1], r[2]) not in valid_pairs]
            if obsolete_ids:
                placeholders = ",".join("?" for _ in obsolete_ids)
                conn.execute(
                    f"DELETE FROM personal_associations WHERE id IN ({placeholders});",
                    obsolete_ids,
                )

        for assoc in metric_computed:
            save_personal_association(conn, assoc)
            computed.append(assoc)

    computed.sort(key=_association_sort_key)
    return computed


def get_calibrated_prior_and_evidence(
    conn: sqlite3.Connection,
    target_metric: str,
    factor_key: str,
    window_hours: float,
    base_prior: float,
) -> Tuple[float, Optional[str], Optional[Dict[str, Any]]]:
    """
    Consulta se existe associação pessoal aprendida para o par (métrica, fator).
    Se existir (n >= 3), combina o prior biológico com a evidência individual via Shrinkage Bayesiano:
        S_effective = (1 - w) * P0 + w * S_personal
    Retorna (calibrated_prior, evidence_text, personal_stats).
    """
    cur = conn.cursor()
    cur.execute(
        """
        SELECT sample_size, effect_size, shrinkage_factor, confidence,
               mean_delta_pct, metadata_json, window_hours
        FROM personal_associations
        WHERE target_metric = ? AND factor = ?
        ORDER BY ABS(window_hours - ?) ASC
        LIMIT 1;
        """,
        (target_metric, factor_key, window_hours),
    )
    row = cur.fetchone()
    if not row or row[0] < 3:
        return base_prior, None, None

    sample_size = row[0]
    shrinkage = float(row[2] or 0.0)
    confidence = row[3]
    mean_delta = float(row[4] or 0.0)
    meta = json.loads(row[5]) if row[5] else {}
    matched_window = row[6]

    personal_strength = min(0.95, max(0.20, abs(mean_delta) / 25.0))
    calibrated_prior = (1.0 - shrinkage) * base_prior + shrinkage * personal_strength

    pos_fb = meta.get("positive_feedback_count", 0)
    neg_fb = meta.get("negative_feedback_count", 0)
    if neg_fb > pos_fb:
        penalty = min(0.5, 0.15 * (neg_fb - pos_fb))
        calibrated_prior = max(0.15, calibrated_prior - penalty)

    metric_label, _ = METRIC_DISPLAY_MAP.get(target_metric, (target_metric, ""))
    direction = "redução" if mean_delta < 0 else "elevação"

    evidence_text = (
        f"Histórico pessoal (n={sample_size}): associado a {direction} média de "
        f"{abs(round(mean_delta, 1))}% no {metric_label}."
    )

    stats = {
        "sample_size": sample_size,
        "mean_delta_pct": round(mean_delta, 1),
        "cohens_d": row[1],
        "shrinkage_factor": round(shrinkage, 2),
        "confidence": confidence,
        "matched_window_hours": matched_window,
        "feedback_balance": pos_fb - neg_fb,
    }

    return round(calibrated_prior, 3), evidence_text, stats
